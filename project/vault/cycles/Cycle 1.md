---
StartDate: 2026-12-18
EndDate: 2026-12-18
Version: 0.1.0
Priority: 🔴
Status: ✅ Done
DevStatus: ✅ Done
Cycle: "1"
ReviewCount: 0
---

> [!success] **Closed 2026-12-19** (built in 1 day, 2026-12-18)
> All 11 items Done and merged to `master` (`ca180da`, 300 tests then). Every "done when" below was met. Nothing carried over. See the retro at the end.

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

# Retro (2026-12-19)
**Delivered:** the whole core loop. JSON habit templates (`app/data_models/habit.py`), YAML config, SQLite storage with migrations, the schedule engine (daily and set dates per week/month/quarter/year, DST-safe), populate with catch-up and dry runs, the Obsidian habit note (marked block, atomic writes), collecting ticks back, streaks/bonuses/score, and the click CLI (`populate`, `collect`, `today`, `done`, `undo`, `score`, `templates`, `config`). 300 offline tests. First real use started 2026-12-19 with 8 habits.

**Carried over:** nothing; all 11 items Done. Follow-ups found while building were filed as Backlog items: [[Keep habit checkboxes out of Tasks queries]], [[Undo unticks the habit note]], [[Rename packages to circadia]].

**What went well:** building item by item, each merged with tests, kept `master` working throughout; one completion path (`apply_completion`) made `done`, collect and later the TUI agree on scoring; storing UTC and snapshotting points on tasks avoided history bugs.

**What to change:**
- Run populate on a schedule ([[Scheduled populate runs]]): starting real use showed that a missed manual run costs a day's tasks (they come back as missed).
- A first populate mid-week creates that week's past tasks; starting cleanly needed a one-off script. A "start from today" rule for new habits (or [[Pause and retire templates]]) should cover it.
- Open questions carried into cycle 2: the Tasks-query choice (recommend a `#habit` tag) and whether "missed = expired undone" is the right rule ([[Scoring and streaks]]).

