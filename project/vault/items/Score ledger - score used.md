---
FileType: 🚥 Dev Item
Type: Feature
Status: Backlog
Priority: 🟡
Bucket: core
Cycle: "2"
DependsOn: "[[Scoring and streaks]], [[SQLite schema and repository]]"
StartDate: 
EndDate: 
tags: [core, scoring]
---
# Summary
Points are just a score for now, but you want to be able to record **score used**: spend some of your total and keep a record of it. The `score_entries` table is created in cycle 1; this item adds the commands and views.

# Development Plan
- [ ] `circadia score use POINTS [--note "new book"]` adds a `used` entry (stored as negative points).
- [ ] `circadia score adjust POINTS --note …` for corrections.
- [ ] `circadia score history [--since …]`: earned (by task) and used entries side by side, with a running balance.
- [ ] Balance = earned − used, shown in `today`, `score` and the TUI.
- [ ] Refuse to spend more than the balance, unless `--allow-negative` is given.
- [ ] Tests: balance maths, refusal, history ordering.

# Decisions
- **Points are just a score; a "score used" entry is wanted early** (Ben, 2026-12-17).

# Notes from cycle 1 (2026-12-18)
- Cycle 1 already built `ScoreRepository` (`add_entry`, `list`, `total`; `used` must be ≤ 0) and `Scorer.score()` includes entries, so this item is mostly the CLI/TUI commands and the balance refusal. `circadia score` shows the total but has no `use`/`adjust`/`history` subcommands yet.

# Dependencies
##### Depends on
- [[Scoring and streaks]]
- [[SQLite schema and repository]] (`score_entries`)
##### Requires
- Nothing extra

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
-
