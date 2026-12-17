---
FileType: 🚥 Dev Item
Type: Feature
Status: Planned
Priority: 🔴
Bucket: data
Cycle: "1"
DependsOn: "[[Habit template model]], [[Config service]]"
StartDate: 
EndDate: 
tags: [data, db]
---
# Summary
Store tasks and score entries in SQLite (via the existing `libs/db/sqlite.py`), behind repositories so the rest of the app never writes SQL. Templates stay as JSON files, but every task row holds its own copy of the points and rules, so the database alone can reproduce the score.

# Development Plan
- [ ] Migration runner: numbered files in `app/migrations/`, a `schema_version` table, applied on startup.
- [ ] `001_init.sql`:
  - `tasks`:
    - `id INTEGER PK`, `template_id TEXT`, `name TEXT`
    - `period_key TEXT`, `instance INTEGER`, `created_for DATE`, `created_at_utc`, `expires_at_utc`
    - `points INTEGER`, `scoring JSON` (snapshot), `template_hash TEXT`
    - `status TEXT CHECK (open|done|missed|skipped)`, `completed_at_utc NULL`, `bonus_awarded INTEGER DEFAULT 0`
    - `sink TEXT NULL`, `sink_ref TEXT NULL` (e.g. the note path)
    - `UNIQUE (template_id, period_key, instance)` so populate is idempotent
  - `score_entries (id, at_utc, kind CHECK (used|adjust), points, note)` for [[Score ledger - score used]]. The table goes in now so cycle 2 doesn't need a migration.
  - `runs (id, kind, started_at_utc, created, sent, collected, errors)` as a populate/collect audit log
- [ ] `TaskRepository`: `create_if_absent`, `get`, `list(day | period | status | template)`, `mark_done`, `mark_missed`, `set_sink_ref`.
- [ ] `ScoreRepository`: `add_entry`, `list`.
- [ ] Tests on an in-memory database: migrations apply once, the unique key blocks duplicates, round-trips.

# Decisions
- **Tasks snapshot their points** (Ben, 2026-12-17). `template_hash` records which version of the template produced the task.

# Dependencies
##### Depends on
- [[Habit template model]]
- [[Config service]] (`db_path`)
##### Requires
- `libs/db/sqlite.py`

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
- [[Populate command]]
- [[Score ledger - score used]]
