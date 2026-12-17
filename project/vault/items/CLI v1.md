---
FileType: 🚥 Dev Item
Type: Feature
Status: Planned
Priority: 🔴
Bucket: ui
Cycle: "1"
DependsOn: "[[Populate command]], [[Scoring and streaks]]"
StartDate: 
EndDate: 
tags: [ui, cli]
---
# Summary
A `click` CLI around the core: run populate and collect, see today's tasks and the score, and check templates. It's a thin layer; the logic lives in `app/populate.py`, `app/collect.py` and `app/scoring.py`.

# Development Plan
- [ ] Entry point: `[project.scripts] circadia = "app.cli:main"`; add `click` (and `rich` for output). `main.py` stays the devenv router.
- [ ] Commands:
  - `circadia populate [--dry-run] [--at DATETIME]`: collect, then create and send tasks; prints the run report
  - `circadia collect`: only read completions back
  - `circadia today` (the default): today's tasks and status, plus open tasks from longer periods
  - `circadia score`: total, earned this week/month, current streaks
  - `circadia templates [--all]`: active templates with period, next due and current streak; `templates check` validates every file
  - `circadia done TASK_ID` / `circadia undo TASK_ID`: complete a task without Obsidian. It uses the same code path as collect (`mark_done`, bonus included), so the score is identical whichever way a task is ticked; the next populate rewrites the note with it ticked
  - `circadia config`: effective settings
- [ ] Tests with click's `CliRunner` against a temp database and temp vault.
- [ ] Docs: `docs/cli.md` and a quickstart in the README (write a template → `circadia populate` → tick in Obsidian → `circadia collect`).

# Decisions
- **click** (Ben, 2026-12-17).
- **No command per habit.** The CLI works on runs, tasks and templates.
- **Tasks can be checked off outside Obsidian** (Ben, 2026-12-17). The TUI is the main way ([[TUI - today view]]); `done` in the CLI is the same action for scripts.
- `source` on a completion (`obsidian | tui | cli`) records where it was ticked.

# Dependencies
##### Depends on
- [[Populate command]]
- [[Scoring and streaks]]
##### Requires
- `click`, `rich`

# Links
##### Relevant Docs
- [[roadmap]]
- [[Cycle 1]]
##### Prerequisite for
- [[TUI - today view]]
- [[Scheduled populate runs]]
