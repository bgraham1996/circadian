---
FileType: 🚥 Dev Item
Type: Feature
Status: Planned
Priority: 🔴
Bucket: core
Cycle: "1"
DependsOn: "[[SQLite schema and repository]], [[Schedule engine - when is a task due]], [[Sink interface - where tasks are sent]]"
StartDate: 
EndDate: 
tags: [core, populate]
---
# Summary
The heart of circadia. One run loads the active templates, works out which tasks are due, creates the missing ones in the database (with points copied in), marks expired open tasks as missed, and hands the new tasks to the configured sinks, e.g. a daily note in Obsidian.

# Development Plan
- [ ] `app/populate.py`: `populate(now=None, dry_run=False) -> RunReport`:
  1. load templates from `templates_dir`, keeping the `active` ones (bad files reported, not fatal)
  2. expire: open tasks past `expires_at` → `missed`
  3. for each template, `due_instances(...)` → `create_if_absent` (snapshotting points and rules)
  4. send the day's tasks to each sink; store `sink` / `sink_ref`
  5. write a `runs` row with counts and errors
- [ ] **Idempotent:** a second run creates nothing new and re-sends only if the sink says its copy is out of date.
- [ ] **Catch-up:** if the last run was days ago, create the tasks that were missed and mark the expired ones `missed` straight away; the sink gets today's note, not a week of notes.
- [ ] `--dry-run` reports what it would create and send.
- [ ] A sink failing doesn't roll back task creation; the next run retries the send.
- [ ] Tests: first run, second run (no-op), catch-up across days, an inactive template skipped, a template edit not changing existing tasks, a failing sink.

# Decisions
- **Each run checks which templates are active and creates tasks** (Ben, 2026-12-17). There's no per-habit command.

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
