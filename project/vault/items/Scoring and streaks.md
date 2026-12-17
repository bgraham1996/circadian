---
FileType: 🚥 Dev Item
Type: Feature
Status: Planned
Priority: 🔴
Bucket: core
Cycle: "1"
DependsOn: "[[Obsidian completions - reading ticks back]], [[Schedule engine - when is a task due]]"
StartDate: 
EndDate: 
tags: [core, scoring]
---
# Summary
Turn completed tasks into the numbers: total score, current and best streak per habit, and the streak bonus. Every number comes from values stored on the tasks, so editing a template never changes past scores.

# Development Plan
- [ ] `app/scoring.py`:
  - `streak(template_id, as_of)`: consecutive **periods** in which every instance was done. A twice-a-quarter habit counts quarters, not days. The current period doesn't break a streak while it's still open.
  - `best_streak(template_id)`
  - `bonus_for_completion(task)`: when a completion makes the streak a multiple of the task's snapshotted `streak_length`, award its `streak_bonus`. Called by collect, and the result is stored in `tasks.bonus_awarded`.
  - `score(as_of)` = Σ done `points` + Σ `bonus_awarded` + Σ `score_entries.points` (used entries are negative)
  - `completion_rate(template_id, since, until)`
- [ ] Tests: missed tasks break streaks, multi-instance periods, bonus thresholds, a template edit leaving past scores alone, score-used entries reducing the total.

# Decisions
- **Points and bonuses live on the task** (Ben, 2026-12-17: no retroactive changes).
- **A missed task resets the streak to 0.** A grace allowance can come later.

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
