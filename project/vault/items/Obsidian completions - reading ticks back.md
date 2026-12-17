---
FileType: 🚥 Dev Item
Type: Feature
Status: Planned
Priority: 🔴
Bucket: api
Cycle: "1"
DependsOn: "[[Obsidian sink - daily habit note]]"
StartDate: 
EndDate: 
tags: [api, obsidian]
---
# Summary
Fill in `libs/apis/obsidian/reader.py`: read the ticked boxes in the habit notes back and mark those tasks done. This closes the loop: populate sends, you tick in Obsidian, collect brings it back.

# Development Plan
- [ ] Generic lib (`libs/apis/obsidian/reader.py`): read a note's marked block and parse checklist items with their trailing `<!-- task:N -->` ids.
- [ ] `ObsidianSink.collect(since)`: scan the notes for days with open tasks; return a `Completion` per newly ticked line.
- [ ] `app/collect.py`: `collect()` asks every sink, then `mark_done` each task (stamping `completed_at` and working out `bonus_awarded`; see [[Scoring and streaks]]).
- [ ] Rules:
  - ticking an already-done task does nothing (including one done from the TUI or CLI)
  - unticking a done task is **reported, not undone** (Ben, 2026-12-17; may change later). The next note update ticks it again to match the database
  - a tick on an expired task is accepted if it was made before the expiry time (by file mtime), else reported
  - lines without a task id (hand-added) are ignored
- [ ] populate calls collect first, so one run does both.
- [ ] Tests: tick → done, re-collect is idempotent, untick reported, hand-edited notes.

# Dependencies
##### Depends on
- [[Obsidian sink - daily habit note]]
##### Requires
- Nothing extra

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
- [[Scoring and streaks]]
