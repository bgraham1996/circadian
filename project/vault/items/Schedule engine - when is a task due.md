---
FileType: 🚥 Dev Item
Type: Feature
Status: Done
Priority: 🔴
Bucket: core
Cycle: "1"
DependsOn: "[[Habit template model]]"
StartDate: 2026-12-18
EndDate: 2026-12-18
tags: [core, schedule]
---
# Summary
The rules that answer "which tasks should exist by now?" for a template: given its period, `on` dates and `create_at`, plus the current time, return the `(period_key, instance)` pairs that are due. Populate is built on it, so it's pure code with thorough tests.

# Development Plan
- [x] `app/schedule.py`, pure functions only:
  - `period_of(period, day, week_starts_on) -> (period_key, start, end)`
  - `due_instances(template, now, since) -> list[(period_key, instance, created_for, expires_at)]`. `since` lets populate catch up after missed runs without going back forever.
  - `is_expired(task, now)`
- [x] Rules:
  - daily: one instance per day, created at `create_at` local time
  - week/month/quarter/year with `on`: one instance per entry, created on that date at `create_at`; `instance` = the entry's position in `on`
  - without `on`: one instance at the start of the period
  - instances are **independent**: each appears on its own date whatever happened to the others
  - an instance expires at the end of its period
- [x] Edges: 31st in short months, leap years, DST changes, `week_starts_on`, ISO week numbers around New Year.
- [x] Table-driven tests for every period and edge above.

# Decisions
- **Tasks appear on the dates set and don't depend on one another** (Ben, 2026-12-17).
- An `on` date that doesn't exist in a period (e.g. the 31st in a 30-day month) falls on the last day of that month rather than being skipped.

# Progress
- **2026-12-18:** built in `app/schedule.py` on branch `cycle-1/storage-and-schedule`, table-driven tests in `tests/test_schedule.py`.
  - `period_of(period, day, week_starts_on) -> PeriodSpan(key, start, end)`, `instance_dates(template, span)`, `due_instances(template, now, *, since, week_starts_on, tz) -> list[Due]`, `is_expired(expires_at, now)`, `at_local`, `local_zone()`.
  - **Expiry** = the start of the next period at `create_at` (when the next period's tasks would be created), so `create_at` is the day boundary as the roadmap says.
  - `due_instances` always returns the **live** instances (created, not expired); `since` adds expired ones back to that time for catch-up.
  - Week keys are the ISO week of the Monday inside the week, so they stay `YYYY-Www` for any `week_starts_on`.
  - DST: a `create_at` in the spring gap happens an hour later on the clock; in the repeated hour, the first time round. All returned times are UTC, because Python compares same-zone datetimes by wall clock (found by the 25-hour-day test).
  - The local zone comes from `$TZ`, else `/etc/localtime` (Europe/London here), else UTC. No config key for now.
- Merged into `master` 2026-12-18.

# Dependencies
##### Depends on
- [[Habit template model]]
##### Requires
- stdlib `datetime` / `zoneinfo`

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
- [[Populate command]]
- [[Scoring and streaks]]
