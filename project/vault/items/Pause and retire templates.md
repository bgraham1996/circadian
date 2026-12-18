---
FileType: 🚥 Dev Item
Type: Enhancement
Status: Backlog
Priority: 🟢
Bucket: core
Cycle: "2"
DependsOn: "[[Template management]], [[Scoring and streaks]]"
StartDate: 
EndDate: 
tags: [core, templates]
---
# Summary
Pause a habit for a while (holiday, illness) without breaking its streak, or retire it for good while keeping its history.

# Development Plan
- [ ] `circadia templates pause ID --until DATE`: no tasks are created during the pause, and paused periods are skipped (neither counted nor breaking the streak). Stored in a `pauses` table, not the JSON, so the history is in the database.
- [ ] Open tasks when a pause starts become `skipped`, not `missed`.
- [ ] `circadia templates retire ID` sets `active: false` and moves the file to `templates_dir/retired/`; its tasks and score stay.
- [ ] The schedule engine and scoring read pause ranges.
- [ ] Tests: pause mid-streak, pause across a period boundary, retire keeps the score.

# Notes from cycle 1 (2026-12-18)
- Known gap from cycle 1 ([[populate]] doc): setting `active: false` and back to `true` makes the next populate catch up the paused days as missed tasks, which breaks the streak. Pauses should also stop that catch-up.

# Dependencies
##### Depends on
- [[Template management]]
- [[Scoring and streaks]]
##### Requires
- A migration (`pauses`)

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
-
