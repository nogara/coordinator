"""
How the fleet watcher reads its delegates: a snapshot of each one on every
poll, the events between two snapshots, and the counts that a delegate's
REPORT.md and saved inbox add to its settled and report lines.
"""
import os
import re

import fleet
import inbox_state
from watch_domain import named

UNKNOWN_SECONDS = 300
SETTLED = {"idle", "done", "blocked", "error"}
REPORT_HEADINGS = (("questions for the user", "question", "questions"), ("issues filed", "issue", "issues"),
                   ("findings", "finding", "findings"))
MARKDOWN_HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)[\s#]*$")
TOP_LEVEL_LIST_ENTRY = re.compile(r"^(?:[-*+]|\d+[.)])\s+(.*)")
NO_ENTRY_WORDS = {"none", "nothing", "n/a"}
LIST_MARKER = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
CODE_FENCE = re.compile(r"^(`{3,}|~{3,})(.*)$")
COMMENT_END = "-->"


def ended_delegates():
    """Records of delegates ended with delegate_end.py."""
    try:
        return fleet.ended_records()
    except Exception:
        return []


def was_ended(name, was, ended):
    """By session when the watcher saw the delegate alive, so a reused name is not mistaken for it."""
    records = [record for record in ended if isinstance(record, dict)]
    if was.get("session"):
        return any(record.get("session") == was["session"] for record in records)
    return any(record.get("name") == name for record in records)


def transcript_marks(agent):
    try:
        return fleet.transcript_marks(fleet.session_of(agent))
    except Exception:
        return None, None


def report_beside(brief):
    return os.path.join(os.path.dirname(brief), "REPORT.md")


def report_mtime(cwd, name, cwd_is_shared, brief=None):
    """A delegate reports beside its brief, which its terminal's fleet.brief label names.

    Without that label, or with no report there, a repo delegate's report is
    looked for in its worktree's .scratch, and a delegate with no repo's in
    its folder under the briefs folder. A .scratch/REPORT.md in a cwd that
    another watched delegate shares cannot be told apart, so it is not read.
    """
    candidates = [report_beside(brief)] if brief else []
    if cwd and not cwd_is_shared:
        candidates.append(os.path.join(cwd, ".scratch", "REPORT.md"))
    candidates.append(os.path.join(fleet.BRIEFS_DIR, name, "REPORT.md"))
    for path in candidates:
        if os.path.exists(path):
            return path, os.path.getmtime(path)
    return None, None


def indent_of(line):
    return len(line) - len(line.lstrip())


def read_fences(text):
    """The lines that are not in a fenced code block or an HTML comment block, each with its index in
    text.splitlines(), and the line that would close a block the text leaves open, or None. Blocks are matched
    as CommonMark matches them: a code block closes at a fence of the same character, at least as long, with
    nothing after it, a comment closes on the line that holds "-->", and either ends where the list entry that
    holds it ends."""
    outside, block, list_indent = [], None, 0
    for number, line in enumerate(text.splitlines()):
        indent = indent_of(line)
        if block:
            marker, holder_indent = block
            if not (line.strip() and indent < holder_indent):
                if marker == COMMENT_END:
                    closes = COMMENT_END in line
                else:
                    closing = CODE_FENCE.match(line.strip())
                    closes = bool(closing and indent <= holder_indent + 3 and closing.group(1).startswith(marker)
                                  and not closing.group(2).strip())
                if closes:
                    block = None
                continue
            block = None
        item = LIST_MARKER.match(line)
        if item:
            list_indent = len(item.group(0))
        elif line.strip() and not indent:
            list_indent = 0
        content = line[item.end():] if item else line.lstrip()
        holder_indent = list_indent if item or (list_indent and indent >= list_indent) else 0
        may_open = bool(item) or indent <= holder_indent + 3
        if may_open and content.startswith("<!--"):
            if COMMENT_END not in content:
                block = COMMENT_END, holder_indent
                continue
            if not item and content.rstrip().endswith(COMMENT_END):
                continue
        opening = CODE_FENCE.match(content)
        if opening and may_open and not (opening.group(1)[0] == "`" and "`" in opening.group(2)):
            block = opening.group(1), holder_indent
            if not item:
                continue
        outside.append((number, line))
    return outside, " " * block[1] + block[0] if block else None


def lines_outside_code(text):
    return [line for _, line in read_fences(text)[0]]


def headings_in(numbered_lines):
    """The level and lower-case title, without a closing colon, of each Markdown heading among the lines
    read_fences returns, by line index. A heading inside a list entry is left out."""
    headings, list_indent = {}, 0
    for number, line in numbered_lines:
        indent = indent_of(line)
        item = LIST_MARKER.match(line)
        if item:
            list_indent = len(item.group(0))
        elif line.strip() and not indent:
            list_indent = 0
        heading = MARKDOWN_HEADING.match(line)
        if heading and not (list_indent and indent >= list_indent):
            headings[number] = len(heading.group(1)), heading.group(2).strip().rstrip(":").strip().lower()
    return headings


def report_entries(path):
    """The first line of each list entry under each of the report's fixed headings that it has, and under
    their sub-headings, by the heading's title in lower case. An entry that only says there are none, such
    as "None.", is left out. None when the report cannot be read."""
    try:
        with open(path) as report:
            text = report.read()
    except (OSError, TypeError, UnicodeDecodeError):
        return None
    titles = {title for title, _, _ in REPORT_HEADINGS}
    entries, current, current_level, marker_entry = {}, None, 0, None
    outside, _ = read_fences(text)
    headings = headings_in(outside)
    for number, line in outside:
        if marker_entry and line.strip():
            if indent_of(line):
                entries[current].append(marker_entry)
            marker_entry = None
        if number in headings:
            level, title = headings[number]
            if title in titles:
                current, current_level = title, level
                entries.setdefault(current, [])
            elif level <= current_level:
                current = None
            continue
        entry = current and TOP_LEVEL_LIST_ENTRY.match(line)
        if entry:
            words = entry.group(1).strip()
            if words.strip(" .,:;!*_").lower() in NO_ENTRY_WORDS:
                marker_entry = words
            else:
                entries[current].append(words)
    return entries


def report_counts(path):
    """The number of list entries under each of the report's fixed headings, as in "2 questions, 0 issues",
    or None when it has none of them."""
    entries = report_entries(path)
    if not entries:
        return None
    return ", ".join(f"{len(entries[title])} {one if len(entries[title]) == 1 else many}"
                     for title, one, many in REPORT_HEADINGS if title in entries)


def findings_note(count):
    return f" · {count} finding{'s' if count != 1 else ''} in its inbox" if count else ""


def saved_inbox_reader():
    """Reads the inbox mod's saved state once, on first use. None when it cannot be read."""
    loaded = []

    def read():
        if not loaded:
            try:
                loaded.append(inbox_state.saved_inbox(inbox_state.inbox_store()))
            except Exception:
                loaded.append(None)
        return loaded[0]
    return read


def agent_snapshot(names, agents, seen, clock, ended=(), saved_inbox=None):
    saved_inbox = saved_inbox or saved_inbox_reader()
    by_name = named(agents)
    watched_cwds = [by_name[name].get("cwd") for name in names if name in by_name]
    snap = {}
    for name in names:
        a = by_name.get(name)
        was = seen.get(name, {})
        if a is None:
            snap[name] = {"present": False, "ended": was_ended(name, was, ended), "session": was.get("session")}
            continue
        status = a["status"]
        turn_ended = status in SETTLED and (a["turn"] != was.get("turns") or was.get("status") not in SETTLED)
        still_running = a.get("still_running") or ""
        if turn_ended or "responded" not in was:
            responded, compacted = transcript_marks(a)
        else:
            responded, compacted = was.get("responded"), was.get("compacted")
        cwd = a["cwd"]
        brief = a.get("brief")
        path, mtime = report_mtime(cwd, name, watched_cwds.count(cwd) > 1, brief)
        if status is not None and status not in SETTLED and not still_running:
            mtime = was.get("report_mtime", mtime)
        report_written_with_tasks_running = bool(still_running) and mtime != was.get("report_mtime")
        if turn_ended or "findings" not in was or report_written_with_tasks_running:
            inbox = saved_inbox()
            findings = len(inbox_state.open_findings(inbox.get(a["session"]))) if inbox is not None else was.get("findings")
        else:
            findings = was.get("findings")
        counts = was.get("report_counts") if mtime == was.get("report_mtime") and "report_counts" in was \
            else report_counts(path)
        unknown_since = (was.get("unknown_since") or clock.read()) if status is None else None
        without_status_too_long = unknown_since is not None and (
            bool(was.get("stuck")) or clock.awake_seconds_since(unknown_since) >= UNKNOWN_SECONDS)
        snap[name] = {
            "present": True,
            "status": status,
            "turns": a["turn"],
            "asks": a["inbox_asks"],
            "inbox": f"{a['inbox_asks']} · {a['inbox_status']}",
            "report": path,
            "report_beside_brief": bool(brief) and path == report_beside(brief),
            "report_mtime": mtime,
            "report_counts": counts,
            "findings": findings,
            "unknown_since": unknown_since,
            "stuck": without_status_too_long,
            "responded": responded,
            "compacted": compacted,
            "session": a["session"],
            "still_running": still_running,
        }
    return snap


def only_compacted(was, now):
    """The transcript gained a compaction and no assistant entry since the last snapshot."""
    return bool(
        now.get("compacted") and now["compacted"] != was.get("compacted")
        and was.get("responded") and now.get("responded") == was["responded"]
    )


def agent_events(old, new):
    for name, now in new.items():
        was = old.get(name)
        if was is None:
            continue
        if was.get("present") and not now["present"]:
            if not now.get("ended"):
                yield f"gone {name}"
            continue
        if not now["present"] or not was.get("present"):
            continue
        became_settled = now["status"] in SETTLED and was.get("status") not in SETTLED
        turn_ended = now["status"] in SETTLED and (now["turns"] != was.get("turns") or became_settled)
        if turn_ended and (now["status"] in ("blocked", "error") or not only_compacted(was, now)):
            yield f"settled {name} {now['status']}{findings_note(now.get('findings'))}"
        if now["stuck"] and not was.get("stuck"):
            yield f"unknown {name}"
        if now["asks"] > was.get("asks", 0):
            yield f"ask {name} {now['inbox']}"
        report_moved = (bool(was.get("report")) and now["report"] != was.get("report")
                        and not now.get("report_beside_brief"))
        if now["report_mtime"] and now["report_mtime"] != was.get("report_mtime") and not report_moved:
            counts = f" · {now['report_counts']}" if now.get("report_counts") else ""
            running = f" · {now['still_running']}" if now.get("still_running") else ""
            yield f"report {name} {now['report']}{counts}{findings_note(now.get('findings'))}{running}"
