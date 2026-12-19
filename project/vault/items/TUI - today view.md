---
FileType: 🚥 Dev Item
Type: Feature
Status: In Progress
Priority: 🟡
Bucket: ui
Cycle: "2"
DependsOn: "[[CLI v1]]"
StartDate: 2026-12-18
EndDate: 
tags: [ui, tui, textual]
---
> [!info] 2026-12-18: first version on branch `cycle-2/tui`: `circadia tui` (`app/tui.py`), styled after hourglass's TUI (top bar, hairline panels, footer keys; `circadia`/`terminal` themes via a new `ui.theme` setting). Panels: today, this week (one row per weekly habit), habits (score, 10-period history, streaks), runs. Keys `space`/`u` tick/untick via `apply_completion(via="tui")`/`undo_done`, `p` populate, `c` collect, `t` templates. 16 pilot tests (316 total pass). Doc: [[tui]].
> [!info] 2026-12-18: `?` help screen (keys + marks legend); `space` in the templates dialog switches a template on/off via `app/template_files.set_active` (shared with the new `circadia templates enable|disable`). 325 tests pass.
> [!info] 2026-12-19: clear (terminal) background in both themes; activity heatmap panel (`app/heatmap.py`, key `a`): brightness = share of that day's tasks done (per-day, not global), colour = that day's score, pink → cyan relative to the best day in view. Clear background needed `ansi=True` on the theme (fix `213ca8b`). All merged to `master` (`ff14eb2`); 334 tests pass.
> [!todo] Left: "use score" dialog (needs [[Score ledger - score used]]); checked-in screenshots.

# Summary
A Textual TUI (`circadia tui`) for looking at and managing everything in one place: today's tasks, the score and streaks, the templates, and the last runs. It's also the way to **check off tasks when you're not in Obsidian**.

# Development Plan
- [x] Screens (as panels on one screen; templates is a dialog):
  - **Today**: today's tasks and open longer-period tasks, with status, points and streak
  - **Templates**: active/inactive, period, next due, current streak; toggle `active` with `space` (done 2026-12-18)
  - **Score**: balance, earned vs used, and a "use score" dialog (with [[Score ledger - score used]])
  - **Runs**: recent populate/collect runs and their errors
- [x] **Check off tasks:** `space` marks the selected task done (and undoes it), going through the same `mark_done` path as collect, so points and streak bonuses match. The next populate updates the Obsidian note to show the tick.
- [x] Other keys: `p` populate now, `c` collect now
- [x] `?` help
- [x] Uses the same app functions as the CLI; no logic in the TUI.
- [x] Tests with Textual's pilot
- [x] Activity heatmap panel and a clear (terminal) background, as hourglass (added 2026-12-19)
- [ ] Screenshots checked in both themes (looked at by hand on 2026-12-18; none saved)

# Decisions
- **Textual** (Ben, 2026-12-17).
- **Tasks must be checkable from the TUI, not only from Obsidian** (Ben, 2026-12-17).

# Notes from cycle 1 (2026-12-18)
- Use `app.collect.apply_completion(..., via="tui")` for checking off (what `circadia done` uses) and `TaskRepository.undo_done` for undo. Undo has the same caveat as the CLI: a tick still in the Obsidian note is collected again (see [[Undo unticks the habit note]]).

# Dependencies
##### Depends on
- [[CLI v1]]
##### Requires
- `textual`

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
-
