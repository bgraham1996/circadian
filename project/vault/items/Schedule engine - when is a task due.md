---
FileType: 🚥 Dev Item
Type: Feature
Status: Planned
Priority: 🔴
Bucket: core
Cycle: "1"
DependsOn: "[[Habit template model]]"
StartDate: 
EndDate: 
tags: [core, schedule]
---
# Summary
The rules that answer "which tasks should exist by now?" for a template: given its period, `on` dates and `create_at`, plus the current time, return the `(period_key, instance)` pairs that are due. Populate is built on it, so it's pure code with thorough tests.

# Development Plan
- [ ] `app/schedule.py`, pure functions only:
  - `period_of(period, day, week_starts_on) -> (period_key, start, end)`
  - `due_instances(template, now, since) -> list[(period_key, instance, created_for, expires_at)]`. `since` lets populate catch up after missed runs without going back forever.
  - `is_expired(task, now)`
- [ ] Rules:
  - daily: one instance per day, created at `create_at` local time
  - week/month/quarter/year with `on`: one instance per entry, created on that date at `create_at`; `instance` = the entry's position in `on`
  - without `on`: one instance at the start of the period
  - instances are **independent**: each appears on its own date whatever happened to the others
  - an instance expires at the end of its period
- [ ] Edges: 31st in short months, leap years, DST changes, `week_starts_on`, ISO week numbers around New Year.
- [ ] Table-driven tests for every period and edge above.

# Decisions
- **Tasks appear on the dates set and don't depend on one another** (Ben, 2026-12-17).
- An `on` date that doesn't exist in a period (e.g. the 31st in a 30-day month) falls on the last day of that month rather than being skipped.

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
