# Restart

The user restarts a coordinator with `/clear`, then `/coordinator <domain>`,
to load a changed skill. To load a new Claude Code version as well, the
session exits and a new one starts in the same terminal. Either way this
session's conversation is gone, so the notes are all that carries over.

`scripts/coordinator_restart.py` does the second kind, and starts or stops
a coordinator: `ask` sends these steps, and `restart <domain>` exits the
session that replied ready and starts a new one. Its `--help` has the rest.

## Before the restart

When the user, another coordinator or that command asks for a restart, take
these steps, then reply with the line the ask names, "ready for /clear" or
"ready for restart":

1. Close each open ask whose answer the notes already record, citing that
   line.
2. Bring the notes file's Open section up to date in place: each open item's
   state, each delegate's handle, and each open ask as an `Ask:` sentence
   with its options. Add no section for the handoff. Commit the notes when
   Git tracks them.
3. Stop the fleet watcher, each monitor, each scheduled check-in, and each
   background task or subagent. A watcher-check line that arrives after you
   reply ready needs no action.

## After the restart

The new session runs Start, as SKILL.md says. Its report raises each open
ask again.
