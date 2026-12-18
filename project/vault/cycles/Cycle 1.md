---
StartDate: 2026-12-18
EndDate:
Version: 0.1.0
Priority: 🔴
Status: In Progress
DevStatus: In progress
Cycle: "1"
ReviewCount: 0
---

> [!summary] **Status 2026-12-18** (day 1)
> All 11 items Done and merged to `master` (CLI v1 merged 2026-12-18; 300 tests pass). Every "done when" below is met. Ready to close (retro + carry-overs) when Ben says so. Open questions for Ben: the Tasks-query item (Backlog: "Keep habit checkboxes out of Tasks queries"); whether "missed = expired undone" is the right rule ([[Scoring and streaks]]).

# Cycle Objectives
**Core loop:** templates → populate → Obsidian note → collect → score.

Done when:
- `circadia populate` reads the active templates, creates today's tasks in SQLite with their points copied in, and writes a habit note into Obsidian
- ticking boxes in that note, then `circadia collect` (or the next populate), marks the tasks done
- `circadia today` and `circadia score` show the tasks, streaks and score; editing a template doesn't change past scores
- daily templates, and templates with set dates per week/month/quarter/year (each task independent), all work
- a task can also be checked off with `circadia done` (the TUI follows in cycle 2), with `uv run pytest` covering the schedule engine and scoring thoroughly

# Cycle Metadata
- Plan and decisions: [[roadmap]]
- Build order: template format → model + config + sink interface → storage + schedule engine → populate → Obsidian note → completions → scoring → CLI
- No open questions. Habit notes go to the Immrama vault's `Habits/` folder.

# Dev Items in Cycle
1. [[Habit template format]]
2. [[Habit template model]]
3. [[Config service]]
4. [[Sink interface - where tasks are sent]]
5. [[SQLite schema and repository]]
6. [[Schedule engine - when is a task due]]
7. [[Populate command]]
8. [[Obsidian sink - daily habit note]]
9. [[Obsidian completions - reading ticks back]]
10. [[Scoring and streaks]]
11. [[CLI v1]]
