"""
How the fleet watcher finds new issues and pull requests: the open ones
created in each repo the domain owns, read with one GraphQL query per repo,
newest first. The domain owns the checkouts its backlog's Boundary names
before the line that starts "Adjacent", bold or not.

A pull request from the GitHub account gh is signed in as is skipped: it is
the user's own or a delegate's. That login is read once per watcher.

Each repo's record holds when it was last read and the numbers already
seen, so a restarted watcher reports none again. A repo read for the first
time records the time and reports nothing. An item is left for a later
poll until it is GRACE_SECONDS old, so the session that opened it has time
to record it. An item is reported once, unless the backlog or an open
item in the coordinator's inbox names it.
"""
from __future__ import annotations

import datetime as dt
import functools
import json
import re

import fleet
import inbox_state
from watch_prs import run_json

ADJACENT_LINE = re.compile(r"^\s*(?:[-*+]\s+)?(?:\*\*|__)?Adjacent\b", re.MULTILINE)
GRACE_SECONDS = 300
OVERLAP_SECONDS = 1200
PAGES_PER_POLL = 5
NEWEST_OPEN = "first: 50, states: OPEN, orderBy: {field: CREATED_AT, direction: DESC}"
PAGE_FIELDS = "pageInfo { hasNextPage endCursor }"
OPENED_QUERY = f"""query($owner: String!, $name: String!, $withIssues: Boolean!, $withPulls: Boolean!,
    $issuesCursor: String, $pullsCursor: String) {{
  repository(owner: $owner, name: $name) {{
    issues({NEWEST_OPEN}, after: $issuesCursor) @include(if: $withIssues) {{
      {PAGE_FIELDS} nodes {{ number title url createdAt }} }}
    pullRequests({NEWEST_OPEN}, after: $pullsCursor) @include(if: $withPulls) {{
      {PAGE_FIELDS} nodes {{ number title url createdAt author {{ login }} }} }} }} }}"""


class ReadFailed(Exception):
    pass


def epoch(stamp):
    return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


@functools.lru_cache(maxsize=None)
def signed_in_login():
    """The GitHub user gh is signed in as. A failed read raises, so it is not cached."""
    data, failure = run_json("gh", "api", "user")
    login = data.get("login") if isinstance(data, dict) else None
    if not login:
        raise ReadFailed(failure or "gh api user gave no login")
    return login


def open_since(slug, cutoff):
    """The repo's open issues, and other accounts' open pull requests, created at or after cutoff, and why
    GitHub did not give them. Either is None. A pull request has "opened_by", its author's login."""
    owner, name = slug.split("/", 1)
    found = []
    cursors = {"issues": None, "pullRequests": None}
    for _ in range(PAGES_PER_POLL):
        command = ["gh", "api", "graphql", "-f", f"query={OPENED_QUERY}", "-f", f"owner={owner}", "-f", f"name={name}"]
        for kind, variable in (("issues", "Issues"), ("pullRequests", "Pulls")):
            command += ["-F", f"with{variable}={json.dumps(kind in cursors)}"]
            if cursors.get(kind):
                command += ["-f", f"{variable.lower()}Cursor={cursors[kind]}"]
        data, failure = run_json(*command)
        repository = ((data or {}).get("data") or {}).get("repository") if isinstance(data, dict) else None
        if not repository:
            return None, failure or "GitHub's answer held no repository"
        for kind in list(cursors):
            page = repository[kind]
            reached_cutoff = False
            for node in page["nodes"]:
                if not node:
                    continue
                if epoch(node["createdAt"]) < cutoff:
                    reached_cutoff = True
                    break
                if kind == "issues":
                    found.append(node)
                    continue
                login = (node["author"] or {}).get("login") or "ghost"
                if login != signed_in_login():
                    found.append({**node, "opened_by": login})
            if reached_cutoff or not page["pageInfo"]["hasNextPage"]:
                del cursors[kind]
            else:
                cursors[kind] = page["pageInfo"]["endCursor"]
        if not cursors:
            break
    return found, None


def named_in(text, slug, item, needs_link):
    """A link to the issue or pull request, owner/name#<number> in any case, or a bare #<number> when the
    domain watches one repo."""
    number = item["number"]
    path = "pull" if "opened_by" in item else "issues"
    if re.search(rf"{re.escape(slug)}(?:/{path}/|#){number}(?!\d)", text, re.IGNORECASE):
        return True
    return not needs_link and bool(re.search(rf"(?<![\w/])#{number}(?!\d)", text))


def event_line(slug, item):
    if "opened_by" in item:
        return f"pr {slug}#{item['number']} opened by {item['opened_by']} · {item['title']} · {item['url']}"
    return f"issue {item['number']} · {item['title']} · {item['url']}"


def opened_lines(slugs, seen, now, fetch, backlog_text, inbox_text):
    """The lines for this poll's new issues and pull requests, each repo's new record, and why each failed
    repo's read failed.

    fetch(slug, cutoff) returns what open_since does.
    """
    lines, records, failed = [], {}, {}
    needs_link = len(slugs) > 1
    for slug in sorted(slugs):
        record = seen.get(slug)
        if not isinstance(record, dict) or not isinstance(record.get("read_at"), (int, float)):
            records[slug] = {"read_at": now, "numbers": {}}
            continue
        cutoff = record["read_at"] - OVERLAP_SECONDS
        try:
            items, failure = fetch(slug, cutoff)
            if items is None:
                raise ReadFailed(failure)
            numbers = {key: created for key, created in (record.get("numbers") or {}).items() if created >= cutoff}
            new_lines = []
            for item in sorted(items, key=lambda node: node["number"]):
                key, created = str(item["number"]), epoch(item["createdAt"])
                if key in numbers or now - created < GRACE_SECONDS:
                    continue
                numbers[key] = created
                if not any(named_in(text, slug, item, needs_link) for text in (backlog_text, inbox_text)):
                    new_lines.append(event_line(slug, item))
        except ReadFailed as error:
            failed[slug], records[slug] = str(error), record
            continue
        except Exception as error:
            failed[slug], records[slug] = f"new issue and PR read failed: {type(error).__name__}: {error}"[:300], record
            continue
        lines += new_lines
        records[slug] = {"read_at": now, "numbers": numbers}
    return lines, records, failed


def owned_repos(text, cache):
    """Repos of the checkouts the backlog's Boundary names before its line that starts "Adjacent"."""
    boundary = fleet.section_text(text, "## Boundary")
    adjacent = ADJACENT_LINE.search(boundary)
    owned = boundary[:adjacent.start()] if adjacent else boundary
    return fleet.boundary_repos(f"## Boundary\n{owned}", cache)


def domain_watch_sources(domain, agents, store=None):
    """The repos the domain owns, the backlog's text, and the text of the open items in the coordinator's
    saved inbox."""
    herd = fleet.Fleet(agents=agents)
    text = herd.text(domain)
    coordinator = herd.coordinator_of(domain)
    inbox_text = ""
    if coordinator:
        try:
            saved = inbox_state.saved_inbox(store or inbox_state.inbox_store()).get(fleet.session_of(coordinator)) or {}
        except (fleet.CheckError, OSError, ValueError):
            saved = {}
        items = ((saved.get("ledger") or {}).get("items")) or []
        inbox_text = json.dumps(items, ensure_ascii=False)
    return owned_repos(text, herd.checkouts), text, inbox_text
