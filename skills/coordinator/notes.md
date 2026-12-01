# Notes

A domain's notes are two Markdown files in `<notes_dir>`:

- The notes file, `<domain>-notes.md`, is the entry point. It says what the
  domain owns, links the domain's longer documents, and holds the user's
  standing decisions and the items in flight. You read it whole at every
  start, so it stays small.
- The second file, `<domain>-later.md`, beside it, holds parked items and
  finished work. You search it and do not read it whole.

The scripts read these two names. They also read `<domain>-backlog.md`, the
older name of the notes file, when no file has the new name. Every other
document the notes link can live wherever the project keeps documents.

`<scripts>` below is this skill's `scripts/` folder.

## Where each kind of text goes

| Kind of text | Where it goes | When you read it |
|---|---|---|
| What the domain owns and borders | Notes file, `## Boundary` | Every start |
| Where the domain's longer documents are, including the second file | Notes file, `## References` | Every start |
| A decision of the user's for every later case: an approval, a limit or a refusal, in their words with its date | Notes file, `## Standing yes` | Every start |
| An item in flight | Notes file, `## Open` | Every start |
| A question for the user | The inbox item, and an `Ask:` sentence in the item in Open | The `Ask:` at every start |
| An idea not started, a problem seen once, work set aside until a date or an event | Second file, `## Later` | Its first line at every start, the rest when you search |
| What finished | Second file, `## Done`, for recent work. Git history for the rest | When you search |
| A product, design or architecture decision | The project's own record, such as an ADR folder, a spec or a docs page. A domain with none keeps one decisions file with its documents, linked from References | When an item or a brief links it |
| A plan, research, evidence or findings | A document where the domain keeps documents, linked from References or from the item | When the item needs it |
| One delegate's task and its result | `BRIEF.md` and `REPORT.md` in its worktree | When it settles |

The notes file holds only Boundary, References, Standing yes and Open, in
that order. The second file holds only Later and Done. Notes in one piece,
an older shape, keep Done at the end of the notes file. Keep coordinator
state in these files, where the scripts read it. Claude
Code's memory folder is out of the scripts' reach.

## Open or Later

- An item is in Open while work on it is in flight: a delegate works on
  it, it is queued to start, the user owes an answer, or it waits on a
  named person, PR or check. Its text is its state now and what to do when
  the wait ends.
- An item is in Later when nothing is in flight. Its first line gives its
  title and what wakes it, such as a date, a merge or the user's yes,
  because that line is all a start shows.
- An `Ask:` and a delegate's handle are only ever in Open.
- A yes the user gave for one night or one plan goes in its item. Standing
  yes holds only what governs every later case.
- A References line says what the document is, where it is, and when to
  read it.

Text leaves the notes for a document of its own in three cases:

- Someone other than you must read it: a delegate, the user or a teammate.
- It outlives the item, as a decision does. The item keeps each decision
  its next step depends on, one line each, and links the record.
- It is a document, such as a plan or findings. An item still over about
  1.5 KB after its decisions have moved is usually one.

## An example

The notes file, `search-notes.md`:

```markdown
# search notes

Search in the storefront app: the query box, ranking and the results page.

## Boundary

Owns `~/src/app` and `~/src/search-index`.

Adjacent: `~/src/design-system`. A change there needs the user's yes.

## References

- Later and Done: `search-later.md`, beside this file. Search it. Do not read it whole.
- Decisions: `~/src/app/docs/adr/`. Read before changing ranking or the query API.
- Spec: `~/src/app/docs/search.md`. Read before writing a brief.

## Standing yes

- Merge a search PR once review is clean and CI is green (03-02: "Yes, merge those").
- The public query API changes only with a yes (03-09: "Ask me first").

## Open

- **One query per keystroke.** Touches `src/search/query.ts`. Decided: drop the
  debounce (03-14: "Drop it"); reasons in ADR 0012. Ask: keep the old endpoint
  for a release, or remove it now? I recommend keeping it, so older clients
  still work. PR #212.
  search-query | t24 | "search [query]" | ~/src/worktrees/app/search-query | search-query | a1b2c3d4 | sonnet; started 03-14 10:02; brief ~/src/worktrees/app/search-query/.scratch/BRIEF.md
- **Typo tolerance.** Queued behind #212, which changes the same file.
- **Index rebuild, PR #198.** Waits on Sam's review. Then rerun the ranking check.
```

The second file, `search-later.md`:

```markdown
## Later

- **Synonyms from the support log.** Wakes on the user's yes (03-11: "maybe later").
- **Re-measure ranking.** Wakes when #198 merges. due: 2026-04-01

## Done

- 03-13: the results page shows the query time, #208 (4e1f9a2).
```

A new domain starts with both files: the notes file with its four sections,
and the second file with `## Later` and `## Done`, each empty.

## Writing an item

- Write the user's words as a quote after its date, as in
  `(03-14: "Drop it")`. Write each open ask as a sentence that starts
  `Ask:`, followed by its options and your recommendation. The trim check
  finds both by these forms, so a trim cannot drop them unnoticed.
- Write the handle `delegate_start.py` prints in the item, and keep it there
  until the task finishes. The cap check counts a working delegate as yours
  by its session id there when its terminal has no `fleet.domain` label.
- Write each PR's number in its item. The watcher follows the open PRs the
  notes name.
- Mark a step due on a date with `due: YYYY-MM-DD`, in Open or Later. The
  watcher prints a `due` line on that date. Take the marker out once the
  step is done, or change the date.
- When an item's state changes, replace its text. Each commit keeps the
  earlier text, so the notes do not repeat an item's history.
- When an item finishes, take it out of Open and add one line for it to
  Done: the date, what changed, its PR or commit, and any hash or parked path
  the sweep printed. First move any decision of the user's that governs
  later work to Standing yes or the project's record, so nobody asks them
  again.
- An item from another domain's coordinator is marked "from <domain>". It
  goes in Later, or in Open while the domain's notes are in one piece.
  Notes in one piece keep parked items in Open too, until a trim splits
  them.

When `<notes_dir>` is in a Git repo that does not ignore it, commit the
notes by file name, with `git commit --only <notes file> <second file>`,
so other sessions' staged work stays out.

## What `--resume` prints

`<scripts>/fleet_status.py --resume <domain>` is how a coordinator loads its notes at
a start, after compaction and after a restart. For notes in two files it
prints:

1. A warning for a file under the older name that is a separate copy, or
   for a second file the scripts read only in part.
2. An `OVER` line for each part over its limit. When the notes file is
   over, the line names its three largest Open items.
3. The whole notes file, even when it is over its limit.
4. The first line of each Later item, newest last, up to 3,000 characters.
   Then how many older items it leaves out, and the lines they start on.
5. Each Later item that holds an `Ask:`, which belongs in Open.
6. How many local paths in the two files no longer exist.
7. The fleet's status table, and whether your fleet watcher runs.

A notes file within its limit, 20 KB, keeps that whole output under 30,000
characters. That leaves 3,000 for the Later lines and about 7,000 for the
status table and the other lines. A long status table, or Later items that
hold an `Ask:`, can still push it over. A
tool result over 30,000 characters can lose its middle, or arrive as a file
path with a short preview. When the output passes 30,000 characters anyway,
its first line is a `WARNING` that names the notes file: read that file in
parts.

A notes file in one piece still holds Later and Done. For it, `--resume`
prints Boundary, Standing yes and Open. Over its limit, it prints only each
section's size: read Boundary and Standing yes yourself, and search Open for
each delegate and ask you handle. Split it into two files as the trim steps
below say.

A hook that runs after compaction can name `--resume` and the notes file's
path in one line. Load the notes through `--resume` itself: a hook's output
reaches the session whole only up to 10,000 characters.

## Size limits and the rule lines

The notes are in two files once the notes file has no `## Done` section
and the second file exists. A file in one piece keeps its older limits.

| Part | Two files | One piece |
|---|---|---|
| What you read at each start | The whole notes file, 20 KB | Everything outside Done, 40 KB |
| Done | 100 KB | 20 KB |

`notes_limit_kb` and `done_limit_kb` in the config change these limits.
`<scripts>/backlog_check.py <domain>` prints each section's size.

The fleet watcher prints a `rule ·` line for each of these, with its
command:

- Done is over its limit: run `<scripts>/backlog_check.py <domain> --cut-done`.
  It deletes the oldest lines of Done until Done is at most half its limit.
  When Git tracks the file, it deletes only lines the last commit holds, so
  Git keeps them. Otherwise it first saves them to `<notes_dir>/trims/`.
- The notes file is over its limit: take the trim steps below.
- `--resume` hides older Later items, at most once every 7 days: bring the
  user those items as one question, keep or drop each. Delete the dropped
  ones, and give each kept one a short first line that names what wakes it.
- A file under the older name is a separate file: see "The older name".

## Trim the notes

1. Save the text as it is now. When Git tracks the notes, commit both files
   if they have changes, and keep the hash of the last commit. Otherwise
   copy each file to `<notes_dir>/trims/`, with the date in its name.
2. When the notes file is in one piece, split it. Create the second file
   with two sections, `## Later` and then `## Done`. Move the text of the
   notes file's Done section under the second file's `## Done`, and delete
   that section from the notes file. Add a References line that links the
   second file.
3. Sort Open. Take each finished item out, leaving one line for it in Done.
   Move each item with nothing in flight to Later, with a first line that
   names what wakes it. Move each product, design or architecture decision
   to the project's record, leaving one line and the link in its item. Cut
   each item that stays to its state now. Keep the user's words where they
   are the decision, each `Ask:` sentence, each dated step and each handle.
   Move what is still open in any other section into Open or Later, and
   delete that section.
4. When Done is over its limit, run
   `<scripts>/backlog_check.py <domain> --cut-done`. Outside Git, it prints
   the path of the copy it saved.
5. Keep a ledger file beside your work as you cut. List each item you
   dropped with the reason, and each quote of the user's with where it
   went. Words of theirs that govern later work go to Standing yes or the
   project's record. Words about one open item stay in that item. Words
   about finished work are dropped and listed.
6. Write `Trimmed <date>. Earlier text: <commit hash or saved copies>.` as
   the line under the notes file's title.
7. Run `<scripts>/backlog_check.py <domain> --since <hash> --ledger <file>`,
   or `--before <saved notes file> --before <saved second file>` in place of
   `--since <hash>`. Handle each line it prints:
   - The ledger clears a `LOST` line for the user's words when it quotes
     exactly those words with the reason they are dropped, and one for a
     sentence that held an open ask when it repeats the sentence with the
     reason, such as that the user answered.
   - A Standing yes entry ends only on the user's words. Standing yes also
     holds limits, and a limit dropped by mistake lets you act without
     asking. The ledger clears the entry when its line repeats the entry and
     quotes the user's dated words that end it, as in
     `- Merge on green CI (03-02: "Yes"). Ended: (04-01: "Ask me again")`.
   - Put back every other `LOST` line as it was: a Standing yes entry, a
     live delegate's session and an open PR.
   - Put back what each `CHECK` line names unless it is finished or
     answered.
   - A `CHECK` line for a local path that no longer exists: correct the path
     when the file moved. When it was deleted on purpose, reword the mention
     so it no longer starts with `~/` or a folder at the root, such as "the
     removed worktree `search-query`".
8. Have one subagent that did not write the trim read the ledger against
   the earlier text, and put back what it shows was dropped in error.

The trim is done when the check prints no `LOST` line and no `OVER` line,
the reviewer's findings are handled, and both files are committed in one
`git commit --only`, or saved. When `OVER` still prints and only live items
are left, cut each item to its state now, and leave the detail to the PR,
brief, report or record it links. If the line remains, tell the user the
size.

## Notes too large to read

A delegate trims notes whose part read at each start is over 150 KB, about
37,000 tokens, because reading them would fill your context. The config's
`trim_by_delegate_over_kb` changes this size. Start one delegate for the
trim, with these steps as its brief and the two files as its boundary. It
reads the notes section by section and checks what is live against
`fleet_status.py`, the open PRs and `python3 ~/.claude/skills/coordinator/scripts/fleet_term.py ls`. Then it sends you one list of
"is this still open?" questions. It writes the trimmed text to new files and
leaves the notes themselves to you.

Keep working meanwhile, and replace an item's text instead of adding a
note. Before its result lands, the delegate reads what you changed since
step 1, with `git diff <hash> -- <notes file> <second file>` or `diff`
against the saved copies, and carries each change into its text. You
approve the result and copy it over the notes. Then restart as
[restart.md](restart.md) says, so the old text leaves your context.

## The older name

To move a domain to the new name, run
`git mv <domain>-backlog.md <domain>-notes.md` in `<notes_dir>`, or `mv`
outside Git. A session that started before the rename may still write to
the old name. A symbolic link at the old name, committed with the rename,
sends most of those writes to the notes file. Commit the notes by the new
name.

A tool that writes a temporary file and renames it over the old name, such
as `perl -pi`, replaces the link with a separate file. Its edit is then only
in that file. `--resume` and the watcher then name that stray file. Move what
it holds that the notes file lacks into the notes file, then delete it.
