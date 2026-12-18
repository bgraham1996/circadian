---
FileType: 🚥 Dev Item
Type: Feature
Status: Done
Priority: 🔴
Bucket: ui
Cycle: "1"
DependsOn: "[[Populate command]], [[Scoring and streaks]]"
StartDate: 2026-12-18
EndDate: 2026-12-18
tags: [ui, cli]
---
# Summary
A `click` CLI around the core: run populate and collect, see today's tasks and the score, and check templates. It's a thin layer; the logic lives in `app/populate.py`, `app/collect.py` and `app/scoring.py`.

# Development Plan
- [x] Entry point: `[project.scripts] circadia = "app.cli:main"`; add `click` (and `rich` for output). `main.py` stays the devenv router.
- [x] Commands:
  - `circadia populate [--dry-run] [--at DATETIME]`: collect, then create and send tasks; prints the run report
  - `circadia collect`: only read completions back
  - `circadia today` (the default): today's tasks and status, plus open tasks from longer periods
  - `circadia score`: total, earned this week/month, current streaks
  - `circadia templates [--all]`: active templates with period, next due and current streak; `templates check` validates every file
  - `circadia done TASK_ID` / `circadia undo TASK_ID`: complete a task without Obsidian. It uses the same code path as collect (`mark_done`, bonus included), so the score is identical whichever way a task is ticked; the next populate rewrites the note with it ticked
  - `circadia config`: effective settings
- [x] Tests with click's `CliRunner` against a temp database and temp vault.
- [x] Docs: `docs/cli.md` and a quickstart in the README (write a template → `circadia populate` → tick in Obsidian → `circadia collect`).

# Decisions
- **click** (Ben, 2026-12-17).
- **No command per habit.** The CLI works on runs, tasks and templates.
- **Tasks can be checked off outside Obsidian** (Ben, 2026-12-17). The TUI is the main way ([[TUI - today view]]); `done` in the CLI is the same action for scripts.
- `source` on a completion (`obsidian | tui | cli`) records where it was ticked.

# Progress
- **2026-12-18:** built in `app/cli.py` on branch `cycle-1/cli`; doc at [[cli]], quickstart in the README; 17 tests in `tests/test_cli.py` (CliRunner, temp config/db/vault).
  - `[project.scripts] circadia = "app.cli:main"` plus a hatchling `[build-system]` (wheel packages `app`, `libs`) so `uv sync` installs the command. Added `click` and `rich`.
  - All planned commands, plus a global `--config PATH`; `--at` on `populate`, `collect`, `today` and `done`; `config` also shows each sink's health. Exit codes: 0 / 1 reported problems / 2 bad config.
  - `done` and collect share `app.collect.apply_completion`, so scoring is identical either way. **`completed_via`** (migration `002_completed_via.sql`) records `obsidian` / `cli` (the planned `source`). `TaskRepository.undo_done` puts a task back to open, or missed if expired.
  - `undo` can't untick the note (ticks are kept until collected), so it tells you to untick in Obsidian too.
  - `schedule.next_due()` (for `templates`) and `schedule.period_kind()` added; the `python -m app.populate` / `app.collect` stopgaps removed.
- Note: the wheel's top-level packages are the generic names `app` and `libs`, fine inside the project venv but they would clash if installed globally (`uv tool install`). Rename to a `circadia` package before doing that.
- Merged into `master` 2026-12-18.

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
