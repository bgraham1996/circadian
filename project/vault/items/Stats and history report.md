---
FileType: 🚥 Dev Item
Type: Feature
Status: Backlog
Priority: 🟡
Bucket: core
Cycle: "2"
DependsOn: "[[Scoring and streaks]]"
StartDate: 
EndDate: 
tags: [core, reports]
---
# Summary
See how you're doing over time: completion rate per habit, streak history, points per week, and a calendar heatmap of done tasks.

# Development Plan
- [ ] `circadia stats [TEMPLATE] [--since …] [--by week|month]`: completion rate, current/best streak, points earned.
- [ ] A calendar heatmap in the terminal (GitHub-style grid), per habit or for all habits.
- [ ] Built from the task rows (their stored points and status); no stored aggregates.
- [ ] `--json` output, so [[Periodic reviews]] and other tools can reuse it.
- [ ] A Stats screen in the TUI once [[TUI - today view]] exists.
- [ ] Tests on fixed task fixtures.

# Notes from cycle 1 (2026-12-18)
- Cycle 1's `Scorer.habits()` and `circadia score` already give per-habit current/best streak and completion rate; `periods()` and `status_at()` in `app/scoring.py` answer "as of" questions, which a heatmap can reuse.

# Dependencies
##### Depends on
- [[Scoring and streaks]]
##### Requires
- `rich` for the grid

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
- [[Periodic reviews]]
