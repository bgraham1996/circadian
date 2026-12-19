---
type: doc
created: 2026-12-18
updated: 2026-12-18
tags: [docs, cli]
---

# The circadia command

*`uv run circadia …` from the project folder (installed into `.venv` by `uv sync`). Code:
`app/cli.py`, a thin click layer over [[populate]], collect, [[scoring]] and storage. The README has
a quickstart.*

| Command | What it does |
|---|---|
| `circadia` or `circadia today` | Today's tasks with their ids and the score; open tasks from longer periods are listed under "Longer periods" |
| `circadia populate [--dry-run] [--at WHEN]` | Collect ticks, create due tasks, mark expired ones missed, write the [[habit-note]] |
| `circadia collect [--dry-run] [--at WHEN]` | Only read ticks back and mark those tasks done |
| `circadia done ID [--at WHEN]` | Complete a task without Obsidian |
| `circadia undo ID` | Un-complete it: back to open, or missed if it has expired |
| `circadia score` | Total score, earned this week and this month, and each habit's current/best streak and completion rate |
| `circadia templates [--all]` | Active templates (all with `--all`): schedule, next due time, current streak |
| `circadia templates check` | Validate every template file, listing each problem |
| `circadia templates enable ID` / `disable ID` | Switch a template on or off (rewrites `active` in its file; the next populate follows, existing tasks stay) |
| `circadia config` | Effective settings, whether each came from the file or the default, and each sink's health |
| `circadia tui` | The live view: today's tasks, this week's habits, streaks and score; tick with `space` (see [[tui]]) |

**Options.** `--config PATH` goes before the command and uses another config file (like
`$CIRCADIA_CONFIG`; see [[configuration]]). `--at WHEN` pretends it's another time, e.g.
`--at 2026-12-18T09:00` (local time unless it has an offset): handy for backfilling a tick you
forgot (`circadia done 142 --at 2026-12-17T21:00`). `--dry-run` changes nothing.

**Exit codes.** 0 fine, 1 something was reported (a bad template, a sink problem, a refused
`done`), 2 the config file is invalid.

## Done and undo

`circadia done` goes through exactly the same code as a tick read back from Obsidian, so the points
and streak bonus are identical, and the task records where it was ticked (`cli` or `obsidian`). A
task can't be done after it expired; use `--at` to record when you really did it. The next
populate writes it ticked in the note.

`circadia undo` clears the completion and its bonus. If the task is ticked in the Obsidian note,
untick it there too, or the next collect will mark it done again (circadia keeps your ticks in the
note until it has read them, so it can't tell an old tick from a new one).
