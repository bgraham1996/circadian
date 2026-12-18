---
FileType: 🚥 Dev Item
Type: Feature
Status: Done
Priority: 🔴
Bucket: api
Cycle: "1"
DependsOn: "[[Obsidian sink - daily habit note]]"
StartDate: 2026-12-18
EndDate: 2026-12-18
tags: [api, obsidian]
---
# Summary
Fill in `libs/apis/obsidian/reader.py`: read the ticked boxes in the habit notes back and mark those tasks done. This closes the loop: populate sends, you tick in Obsidian, collect brings it back.

# Development Plan
- [x] Generic lib (`libs/apis/obsidian/reader.py`): read a note's marked block and parse checklist items with their trailing `<!-- task:N -->` ids.
- [x] `ObsidianSink.collect(since)`: scan the notes for days with open tasks; return a `Completion` per newly ticked line.
- [x] `app/collect.py`: `collect()` asks every sink, then `mark_done` each task (stamping `completed_at` and working out `bonus_awarded`; see [[Scoring and streaks]]).
- [x] Rules:
  - ticking an already-done task does nothing (including one done from the TUI or CLI)
  - unticking a done task is **reported, not undone** (Ben, 2026-12-17; may change later). The next note update ticks it again to match the database
  - a tick on an expired task is accepted if it was made before the expiry time (by file mtime), else reported
  - lines without a task id (hand-added) are ignored
- [x] populate calls collect first, so one run does both.
- [x] Tests: tick → done, re-collect is idempotent, untick reported, hand-edited notes.

# Progress
- **2026-12-18:** built on branch `cycle-1/obsidian-completions`; 21 tests in `tests/test_collect.py`, including the whole loop (populate → tick in the note → collect → CLI-style done → note re-ticked → next day nothing missed).
  - `ObsidianSink.collect(since)` / `shown_open(since)` / `scan(since)`: reads every note matching `note_path` whose mtime is at/after `since` (the last collect run). Tick time = the note's mtime, or the end of the Tasks plugin's `✅ date` when that's earlier. A task ticked on several notes (long-period tasks appear on each day's note) reports its earliest tick. `[-]` and other plugin statuses aren't done.
  - The checklist parsing lives in `libs/apis/obsidian/reader.py` (built with the sink item); task ids are matched app-side.
  - `app/collect.py`: `collect(settings, conn, *, now, dry_run, sinks, bonus_for) -> CollectReport` (done, notices, errors); `python -m app.collect [--dry-run]` until [[CLI v1]]. `bonus_for` defaults to 0 until [[Scoring and streaks]] supplies it.
  - Untick detection only reports when the note was edited **after** the task was done, so a task done from the CLI isn't mistaken for an untick before the note catches up.
  - Unknown task ids are errors; ticks on skipped tasks and ticks after expiry are notices.
  - populate runs collect as step 0, before expiring, so a tick at 23:50 is never marked missed at 00:30.
- Caveat: tick times come from file mtimes, so a note synced or touched by another tool before collect runs can make a tick look later than it was. The Tasks plugin's done date limits the damage to "end of that day".
- Merged into `master` 2026-12-18.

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
