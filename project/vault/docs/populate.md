---
type: doc
created: 2026-12-18
updated: 2026-12-18
tags: [docs, populate]
---

# Populate

*The main command: it turns active habit templates into today's tasks and sends them to your sinks.
Code: `app/populate.py`. Until [[CLI v1]] adds `circadia populate`, run it with
`uv run python -m app.populate [--dry-run]`.*

## What one run does

0. **Collects** ticks from the sinks first (`app/collect.py`; also runnable on its own with
   `uv run python -m app.collect [--dry-run]`), so a habit ticked before it expired is done before
   step 2 could mark it missed.
1. **Loads templates** from `templates_dir` (see [[configuration]]). Only `active` ones are used. A
   broken file is reported and skipped; it never stops the run.
2. **Expires** open tasks whose time is up: they become `missed`.
3. **Creates** the tasks that are due and don't exist yet, each with its own copy of the template's
   points and rules (see [[habit-template-format]] for when tasks appear and expire).
4. **Sends** the live tasks (open or done, not yet expired) to each sink in `circadia.sinks`, e.g.
   today's habit note in Obsidian, and remembers where each one went.
5. **Logs** the run (counts and any errors) in the database.

It prints a summary, and exits non-zero if anything was reported.

## Safe to run any time

- **Twice in a row creates nothing new.** Tasks are unique per habit, period and date, and sinks are
  sent the same tasks again without duplicating them.
- **Catch-up.** If the last run was days ago, the tasks you missed in between are created and marked
  missed straight away, so streaks stay honest. The sink only gets today's tasks, not a backlog.
  A **new** habit starts from today; it doesn't get a backlog of missed tasks.
- **A failing sink doesn't undo anything.** The tasks stay in the database, the error is reported,
  and the next run sends again. A sink whose settings are wrong (e.g. the vault isn't there) is
  skipped with its problems listed, rather than written to.
- **`--dry-run`** changes nothing anywhere and reports what it would create, mark missed and send,
  including the full text of the habit note it would write.

## Known gaps

- Pausing a habit (`active: false`) and resuming it later would create missed tasks for the paused
  time. Handled by [[Pause and retire templates]] in cycle 2.
- Every run re-sends today's tasks to every sink; the Obsidian sink decides whether the note needs
  rewriting.
