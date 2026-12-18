---
FileType: 🚥 Dev Item
Type: Feature
Status: Backlog
Priority: 🟡
Bucket: ui
Cycle: "2"
DependsOn: "[[CLI v1]]"
StartDate: 
EndDate: 
tags: [ui, tui, textual]
---
# Summary
A Textual TUI (`circadia tui`) for looking at and managing everything in one place: today's tasks, the score and streaks, the templates, and the last runs. It's also the way to **check off tasks when you're not in Obsidian**.

# Development Plan
- [ ] Screens:
  - **Today**: today's tasks and open longer-period tasks, with status, points and streak
  - **Templates**: active/inactive, period, next due, current streak; toggle `active` (once [[Template management]] lands)
  - **Score**: balance, earned vs used, and a "use score" dialog (with [[Score ledger - score used]])
  - **Runs**: recent populate/collect runs and their errors
- [ ] **Check off tasks:** `space` marks the selected task done (and undoes it), going through the same `mark_done` path as collect, so points and streak bonuses match. The next populate updates the Obsidian note to show the tick.
- [ ] Other keys: `p` populate now, `c` collect now, `?` help.
- [ ] Uses the same app functions as the CLI; no logic in the TUI.
- [ ] Tests with Textual's pilot; screenshots checked in both themes.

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
