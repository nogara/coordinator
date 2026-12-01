"""Wait until something in a coordinator's fleet needs attention, then exit.

  fleet_watch.py --domain DOMAIN [--agent NAME]... [--pr REPO#N]...
                 [--state FILE] [--owner TERMINAL]
  fleet_watch.py [--agent NAME]... [--pr REPO#N]... [--state FILE]
                 [--owner TERMINAL]

The state file defaults to <state_dir>/watch/<domain>.json, for --domain
or else the domain of the coordinator in this terminal.

Watches delegates and pull requests, prints one line per event, and exits.
With --domain it finds them on each poll: the domain's live delegates, as
fleet.py finds them, and the open pull requests from the signed-in GitHub
account that the domain's notes name, as fleet_status.py finds them. A
delegate or PR that joins while it runs is watched from then on, with no
line for joining. One that leaves the domain while it still runs, or a PR
that stays open after the backlog stops naming it, is dropped with no line.
A PR whose repo the domain no longer lists stays watched while the backlog
still names it, until it leaves the open state.
--agent and --pr name more to watch, or, without --domain, all of them.
An agent is named by its herdr-core terminal name or address, a PR by its
checkout's path or owner/name, and its number. The owner is
the terminal the watcher reports to: by default the one it runs in.
herdr-core is polled every 5 seconds and GitHub every 90. An urgent
event exits after a 15-second pause that gathers events that happen
together. Other events wait until 10 minutes after the last exit.

Urgent events:

  ask <agent> <count> · <text>   its inbox holds more questions and tasks for the user
  gone <agent>                   no live terminal runs it any more
  unknown <agent>                its terminal has reported no status for 5 minutes
                                 with the Mac awake
  settled <agent> idle|done      finished a turn. A compaction while idle is
                                 not a turn and prints nothing.
  settled <agent> blocked        stopped on a dialog or a question
  settled <agent> error          stopped on an error: read its terminal
                                 A settled line ends with · <n> findings in
                                 its inbox when its saved inbox holds open
                                 findings.
  pr <repo>#<n> merged|closed    the PR left the open state
  pr <repo>#<n> checks failure   checks finished and failed
  pr <repo>#<n> review changes_requested
  pr <repo>#<n> not found        GitHub has no such PR: fix the --pr argument

Other events:

  report <agent> <path> · <n> questions, <n> issues, <n> findings
                                 its REPORT.md changed and its turn ended.
                                 The counts are the list entries under the
                                 report's "Questions for the user", "Issues
                                 filed" and "Findings" headings it has. Then
                                 · <n> findings in its inbox, as for settled,
                                 and · <what still runs> when a task it
                                 started still runs.
  pr <repo>#<n> checks success   checks finished and passed
  pr <repo>#<n> review <state>   review decision changed
  pr <repo>#<n> comments <n>     new reviews or comments from other accounts
  due <date> · <text>            with --domain: a list entry in the notes'
                                 Open or Later section carries due: <date>,
                                 and that date has come. An entry starts with -, *, +
                                 or a number and . or ). One checked off with
                                 [x], or under one, is skipped, and a nested
                                 one is shown after its parent's first words.
                                 It prints once for the date and the entry's
                                 own first 60 characters.
  issue <number> · <title> · <url>
                                 with --domain: an open issue was created in
                                 a repo the domain owns, and neither the
                                 backlog nor an open item in the coordinator's
                                 saved inbox names it. watch_issues.py says
                                 how. Each issue prints once.
  pr <owner>/<repo>#<n> opened by <login> · <title> · <url>
                                 with --domain: another GitHub account than
                                 the signed-in one opened a pull request in a
                                 repo the domain owns, and neither names it,
                                 as for issue. Each prints once.

Lines that end the watch without an event:

  blind hc|notes|<repo> · <reason>
                                 that source failed for 15 minutes with the Mac
                                 awake, or 60 for a GitHub network error: arm again
  owner gone                     the owner's terminal ran no agent in two polls
  parent gone                    the shell that started it exited: arm again
  stopped                        you or a newer watcher stopped this one

Lines that end the watch with exit status 2:

  no agent <name>                no live agent has that name: fix or drop the --agent argument
  no notes <domain> · <why>      --domain names no readable notes file with an Open section
  old state <file> · <what to do>
                                 --domain alone on a state file from a watcher
                                 older than --domain: arm once with --domain
                                 and the last watcher's --agent and --pr
  locked <pid>                   the watcher holding the state file's lock did not stop

Lines printed after the events, when the owner is a coordinator.
They never end the watch on their own:

  ended <agent> holds <repo>#<n> · resume: <command>
                                 an event above is for the PR of a delegate
                                 you ended with delegate_end.py. Run the
                                 command to give it the work.
  rule · <text>                  a standing rule and its command: delegates
                                 quiet for over a day, notes over a size
                                 limit or with a stray copy, Later items that
                                 --resume hides (at most weekly), and an update
                                 to these skills, checked at most daily. Follow
                                 each.

A delegate ended with delegate_end.py prints no `gone` and no `no agent`.

`alive` is printed every 10 minutes while nothing fires, so Claude Code
sees output and sends no quiet-task check-in. It needs nothing.

The state file keeps the last snapshot, held events, the last exit time and
when the Later review line last printed, so a change made while the watch was not running fires once it is armed
again. The first run with a new state file records a snapshot and waits,
apart from `due` lines, which print once whenever their date has come.
A delegate that comes back after `gone` starts a new snapshot. It also
keeps what the watcher watched, and --domain starts from that list, so a
delegate or PR from a watcher armed with --agent and --pr keeps its events.
A delegate or PR named one way by --agent or --pr and another by --domain
(terminal address or name, checkout path or owner/name) shares one
snapshot, so switching between the forms neither loses nor repeats events.

A watcher holds a lock on <state>.lock while it runs. Starting one stops
the watcher holding that lock. Under Claude Code, a watcher started with a
trailing & cannot wake the session when it exits, so it refuses to start
and messages the owner instead.

While it runs, it labels its terminal fleet.waiting.<task ID>, as
waiting_label.py says.
"""
