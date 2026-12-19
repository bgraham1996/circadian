---
type: wiki
subtype: design
tags: [design, architecture]
---

# Design

*Engineering-facing design notes for circadia: architecture, decisions, process. User-facing docs are in `docs/` ([[overview]]).*

## Architecture (2026-12-18, end of cycle 1)

```mermaid
flowchart LR
  T[templates_dir/*.json] -->|load_templates| P[populate]
  CFG[config.yaml] -->|load_settings| CLI[circadia CLI]
  CLI --> P
  CLI --> C[collect]
  P -->|0. first| C
  P -->|due_instances| S[schedule.py]
  P -->|create / expire| DB[(SQLite: tasks, score_entries, runs)]
  P -->|send live tasks| O[ObsidianSink]
  O -->|Habits/H-date.md| V[Immrama vault]
  V -->|ticks| O
  O -->|Completion| C
  C -->|apply_completion + bonus| DB
  DB --> SC[scoring.py]
  SC --> CLI
```

Layers, from the bottom:
- **`libs/`** (generic, no circadia logic): `config/` (YAML → validated frozen dataclasses),
  `db/` (sqlite helper, numbered migrations), `apis/obsidian/` (marked blocks, checklists, vault
  guard, atomic writes), `logs/`.
- **`app/data_models/habit.py`**: `HabitTemplate` (validated JSON), `Task` (a snapshot of the
  template's name and scoring at creation), enums.
- **`app/schedule.py`**: pure date logic: periods, instance dates, due/expired instances, DST,
  next due. Returns UTC times (Python compares same-zone datetimes by wall clock).
- **`app/storage/`**: `open_db` + repositories (`TaskRepository`, `ScoreRepository`,
  `RunRepository`); `app/migrations/NNN_*.sql`. The only place SQL lives.
- **`app/sinks/`**: the `Sink` protocol (`send`, `collect`, `check`), a registry keyed by config
  name, `MemorySink` (tests), `ObsidianSink`.
- **`app/populate.py`, `app/collect.py`, `app/scoring.py`**: the use cases. `collect.apply_completion`
  is the single path by which a task becomes done (sinks and `circadia done`).
- **`app/cli.py`**: click + rich; no logic of its own.
- **`app/tui.py`**: Textual, styled after hourglass's TUI; a front-end over the same use cases
  (ticks go through `apply_completion(via="tui")`). `app/heatmap.py` is its pure activity heatmap.
- **`app/template_files.py`**: the only code that writes template JSON (`set_active`, used by
  `circadia templates enable|disable` and the TUI's on/off switch).

Invariants worth keeping:
- Tasks are unique per `(template_id, period_key, instance)`, so populate is idempotent.
- Points, scoring rules and bonuses live on the task; nothing recomputes the past from templates.
- All stored datetimes are UTC and timezone-aware; naive datetimes are rejected at the edges.
- Only the block between `<!-- circadia:start -->` / `<!-- circadia:end -->` is circadia's in a note.

Tests: `uv run pytest` (offline; temp databases and temp vaults). The roadmap and the decisions
behind all this are in [[roadmap]].

## Project-management vault

Dev items are notes carrying `FileType: 🚥 Dev Item` frontmatter (create with the `dev-item`
template in `vault_infra/templates/`); the [[Dev Items]] Obsidian **Bases** board queries them
into Board / Backlog / By Bucket / By Cycle views.
