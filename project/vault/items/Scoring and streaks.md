---
FileType: 🚥 Dev Item
Type: Feature
Status: Done
Priority: 🔴
Bucket: core
Cycle: "1"
DependsOn: "[[Obsidian completions - reading ticks back]], [[Schedule engine - when is a task due]]"
StartDate: 2026-12-18
EndDate: 2026-12-18
tags: [core, scoring]
---
# Summary
Turn completed tasks into the numbers: total score, current and best streak per habit, and the streak bonus. Every number comes from values stored on the tasks, so editing a template never changes past scores.

# Development Plan
- [x] `app/scoring.py`:
  - `streak(template_id, as_of)`: consecutive **periods** in which every instance was done. A twice-a-quarter habit counts quarters, not days. The current period doesn't break a streak while it's still open.
  - `best_streak(template_id)`
  - `bonus_for_completion(task)`: when a completion makes the streak a multiple of the task's snapshotted `streak_length`, award its `streak_bonus`. Called by collect, and the result is stored in `tasks.bonus_awarded`.
  - `score(as_of)` = Σ done `points` + Σ `bonus_awarded` + Σ `score_entries.points` (used entries are negative)
  - `completion_rate(template_id, since, until)`
- [x] Tests: missed tasks break streaks, multi-instance periods, bonus thresholds, a template edit leaving past scores alone, score-used entries reducing the total.

# Decisions
- **Points and bonuses live on the task** (Ben, 2026-12-17: no retroactive changes).
- **A missed task resets the streak to 0.** A grace allowance can come later.

# Progress
- **2026-12-18:** built in `app/scoring.py` on branch `cycle-1/scoring`; doc at [[scoring]]; 27 tests in `tests/test_scoring.py`.
  - Pure core: `status_at(task, at)`, `periods(tasks, as_of, tz) -> [PeriodResult]` (done | missed | open | skipped per period), `current_streak`, `best_streak`. `Scorer(conn, tz)` wraps them: `streak`, `best_streak`, `bonus_for_completion`, `score -> ScoreBreakdown(points, bonus, entries, total)`, `completion_rate`, `habits()` (per-habit overview for `circadia score`).
  - **Missed is judged by time**: a task is missed once it has expired undone (which is when populate marks it), so "as of" questions about the past work and an unmarked expired task still breaks the streak.
  - Gaps with no tasks (paused/new habit) don't break a streak; skipped tasks/periods are neutral.
  - Bonus: only the completion that finishes its period can earn it, judged at the moment the period completed (the latest completion in it), using the completing task's snapshotted rules.
  - collect now uses `Scorer.bonus_for_completion` by default (populate passes its time zone through).
- Merged into `master` 2026-12-18.

# Dependencies
##### Depends on
- [[Obsidian completions - reading ticks back]]
- [[Schedule engine - when is a task due]]
##### Requires
- Nothing extra

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
- [[CLI v1]]
- [[Stats and history report]]
- [[Score ledger - score used]]
