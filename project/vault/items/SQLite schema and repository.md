---
FileType: 🚥 Dev Item
Type: Feature
Status: Done
Priority: 🔴
Bucket: data
Cycle: "1"
DependsOn: "[[Habit template model]], [[Config service]]"
StartDate: 2026-12-18
EndDate: 2026-12-18
tags: [data, db]
---
# Summary
Store tasks and score entries in SQLite (via the existing `libs/db/sqlite.py`), behind repositories so the rest of the app never writes SQL. Templates stay as JSON files, but every task row holds its own copy of the points and rules, so the database alone can reproduce the score.

# Development Plan
- [x] Migration runner: numbered files in `app/migrations/`, a `schema_version` table, applied on startup.
- [x] `001_init.sql`:
  - `tasks`:
    - `id INTEGER PK`, `template_id TEXT`, `name TEXT`
    - `period_key TEXT`, `instance INTEGER`, `created_for DATE`, `created_at_utc`, `expires_at_utc`
    - `points INTEGER`, `scoring JSON` (snapshot), `template_hash TEXT`
    - `status TEXT CHECK (open|done|missed|skipped)`, `completed_at_utc NULL`, `bonus_awarded INTEGER DEFAULT 0`
    - `sink TEXT NULL`, `sink_ref TEXT NULL` (e.g. the note path)
    - `UNIQUE (template_id, period_key, instance)` so populate is idempotent
  - `score_entries (id, at_utc, kind CHECK (used|adjust), points, note)` for [[Score ledger - score used]]. The table goes in now so cycle 2 doesn't need a migration.
  - `runs (id, kind, started_at_utc, created, sent, collected, errors)` as a populate/collect audit log
- [x] `TaskRepository`: `create_if_absent`, `get`, `list(day | period | status | template)`, `mark_done`, `mark_missed`, `set_sink_ref`.
- [x] `ScoreRepository`: `add_entry`, `list`.
- [x] Tests on an in-memory database: migrations apply once, the unique key blocks duplicates, round-trips.

# Decisions
- **Tasks snapshot their points** (Ben, 2026-12-17). `template_hash` records which version of the template produced the task.

# Progress
- **2026-12-18:** built on branch `cycle-1/storage-and-schedule`.
  - `libs/db/migrations.py` (generic): `migrate(conn, dir)` applies `NNN_name.sql` files in order, each in one transaction with its `schema_version` row; bad names/duplicate versions rejected; re-running is a no-op.
  - `app/migrations/001_init.sql`: `tasks`, `score_entries`, `runs` as planned. `runs` also has `finished_at_utc` and `missed`; `errors` is a JSON list. Indexes on `created_for` and `(status, expires_at_utc)`.
  - `app/storage/`: `open_db(path)` (creates the folder, migrates); `TaskRepository` (`create_if_absent` → `(task, created)`, `get`, `find`, `list(day|period_key|status|template_id)`, `overdue(now)`, `mark_done`, `mark_missed`, `set_sink_ref`); `ScoreRepository` (`add_entry`, `list`, `total`; `used` must be ≤ 0); `RunRepository` (`record`, `last(kind)` for populate's catch-up).
  - Status rules: `mark_done` works from open or missed (a tick made before expiry but collected later) and is idempotent; done/skipped can't become missed; skipped can't become done.
  - All times are stored as UTC ISO strings and must be timezone-aware going in. `Task` gained `template_hash` (`HabitTemplate.content_hash()`, 16 hex chars).
- Merged into `master` 2026-12-18.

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
