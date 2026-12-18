---
FileType: 🚥 Dev Item
Type: Feature
Status: Done
Priority: 🔴
Bucket: core
Cycle: "1"
DependsOn: "[[SQLite schema and repository]], [[Schedule engine - when is a task due]], [[Sink interface - where tasks are sent]]"
StartDate: 2026-12-18
EndDate: 2026-12-18
tags: [core, populate]
---
# Summary
The heart of circadia. One run loads the active templates, works out which tasks are due, creates the missing ones in the database (with points copied in), marks expired open tasks as missed, and hands the new tasks to the configured sinks, e.g. a daily note in Obsidian.

# Development Plan
- [x] `app/populate.py`: `populate(now=None, dry_run=False) -> RunReport`:
  1. load templates from `templates_dir`, keeping the `active` ones (bad files reported, not fatal)
  2. expire: open tasks past `expires_at` → `missed`
  3. for each template, `due_instances(...)` → `create_if_absent` (snapshotting points and rules)
  4. send the day's tasks to each sink; store `sink` / `sink_ref`
  5. write a `runs` row with counts and errors
- [x] **Idempotent:** a second run creates nothing new and re-sends only if the sink says its copy is out of date.
- [x] **Catch-up:** if the last run was days ago, create the tasks that were missed and mark the expired ones `missed` straight away; the sink gets today's note, not a week of notes.
- [x] `--dry-run` reports what it would create and send.
- [x] A sink failing doesn't roll back task creation; the next run retries the send.
- [x] Tests: first run, second run (no-op), catch-up across days, an inactive template skipped, a template edit not changing existing tasks, a failing sink.

# Decisions
- **Each run checks which templates are active and creates tasks** (Ben, 2026-12-17). There's no per-habit command.

# Progress
- **2026-12-18:** built in `app/populate.py` on branch `cycle-1/populate`; doc at [[populate]]; 16 tests in `tests/test_populate.py`.
  - `populate(settings, conn, *, now, dry_run, sinks, tz) -> RunReport` (created, missed, sent per sink, errors, `summary()`); `run_populate()` loads config + opens the db. Runnable now as `uv run python -m app.populate [--dry-run]`; `circadia populate` comes with [[CLI v1]].
  - Catch-up uses the last `populate` run's time as `since`, **only for templates that already have tasks**, so a new template starts from today instead of a backlog of missed tasks.
  - Sends all **live** tasks (open or done, not expired; new `TaskRepository.live()`) every run rather than tracking "out of date": sinks must be idempotent, and the Obsidian sink can skip rewriting an unchanged note.
  - A sink whose `check()` reports problems is skipped (problems listed) instead of written to.
  - `--dry-run`: the db, the sinks and the runs table are untouched.
  - Smoke-tested against a temp config: creates today's "Take vitamins" task, a second run creates nothing; the Obsidian sink reports NotImplementedError until its own item.
- Known gap: pausing then re-activating a template would create missed tasks for the paused time ([[Pause and retire templates]]).
- Merged into `master` 2026-12-18.

# Dependencies
##### Depends on
- [[SQLite schema and repository]]
- [[Schedule engine - when is a task due]]
- [[Sink interface - where tasks are sent]]
##### Requires
- Nothing extra

# Links
##### Relevant Docs
- [[roadmap]]
- [[Cycle 1]]
##### Prerequisite for
- [[Obsidian sink - daily habit note]]
- [[CLI v1]]
- [[Scheduled populate runs]]
