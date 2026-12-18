# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## circadia

habit system: JSON habit templates → tasks in SQLite → a daily note in the Immrama Obsidian
vault → ticks read back → streaks and score. GitHub repo is `circadian`; package/CLI is `circadia`.

Python 3.13 managed with [`uv`](https://docs.astral.sh/uv/). Run from inside this directory:

```bash
uv sync             # create/refresh .venv, install deps and the `circadia` command
uv run circadia     # the app CLI (populate | collect | today | done | undo | score | templates | config)
uv run main.py      # devenv scaffold commands (doctor | add-lib | container | setup)
uv run pytest       # run tests (offline, fast; temp dbs and temp vaults only)
```

Gotchas: a real `circadia populate` writes to `~/Vaults/Immrama/Immrama/Habits/` and the db at
`~/.local/share/circadia/`; for experiments point `--config`/`$CIRCADIA_CONFIG` at a temp config.
All stored times are UTC; the schedule uses the machine's zone (`$TZ`, else /etc/localtime).

## Layout

- `app/` — project code: `cli.py`, `populate.py`, `collect.py`, `scoring.py`, `schedule.py`,
  `settings.py`, `data_models/habit.py`, `sinks/` (memory, obsidian), `storage/` + `migrations/`.
- `libs/` — reusable building blocks (add more with `uv run main.py add-lib <domain>`).
- `project/vault/` — the Obsidian project-management vault (dev-item board + docs/wiki/notes).
- `.bootstrap/` — scaffolder machinery kept out of the project's way (the `main.py` command
  surface dispatches into it). Not application code.

Follow the cascading conventions in `~/dev/CLAUDE.md` and `~/CLAUDE.md`.
