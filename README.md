# circadia

A habit system: habits are JSON templates, each day's tasks go into a note in your Obsidian vault,
you tick them off there (or with `circadia done`), and circadia keeps streaks and a score.
(The GitHub repo is `circadian`; the package and command are `circadia`.)

## Quickstart

```bash
git clone git@github.com:bgraham1996/circadian.git && cd circadian
uv sync                                   # installs the `circadia` command into .venv
uv tool install --editable .              # or: put `circadia` on PATH everywhere (source edits are live)

# 1. a habit: copy the example template into the templates folder and edit it
mkdir -p ~/.config/circadia/habits
cp app/habit_templates/base_habit.json ~/.config/circadia/habits/vitamins.json
uv run circadia templates check           # validates every template

# 2. (optional) config: defaults point at ~/Vaults/Immrama/Immrama, notes in Habits/H-<date>.md
cp app/config.default.yaml ~/.config/circadia/config.yaml   # keep only what you change
uv run circadia config                    # effective settings + sink health

# 3. create today's tasks and the habit note
uv run circadia populate --dry-run        # shows the note it would write
uv run circadia populate

# 4. tick boxes in Obsidian, then bring them back (populate also does this first)
uv run circadia collect
uv run circadia                           # today's tasks;  `circadia score` for streaks
```

Run `circadia populate` once a day or more (scheduling it is a cycle-2 item); it's safe to run any
time and catches up after days off.

## Commands

| Command | What it does |
|---|---|
| `circadia` / `circadia today` | Today's tasks with their ids, plus open ones from longer periods |
| `circadia populate [--dry-run] [--at WHEN]` | Collect ticks, create due tasks, mark expired ones missed, write the note |
| `circadia collect [--dry-run] [--at WHEN]` | Only read ticks back |
| `circadia done ID [--at WHEN]` / `circadia undo ID` | Complete (or un-complete) a task without Obsidian |
| `circadia score` | Total, this week, this month, and each habit's streaks |
| `circadia templates [--all]` / `circadia templates check` | List templates with their next due time / validate them |
| `circadia templates enable ID` / `disable ID` | Switch a template on or off |
| `circadia config` | Effective settings, where each came from, sink health |
| `circadia tui` | Live view: today, this week, streaks, score; `space` ticks, `t` switches templates on/off, `?` help |

`--config PATH` before the command uses another config file (like `$CIRCADIA_CONFIG`).

Docs live in the project vault: `project/vault/docs/` (cli, tui, habit-template-format,
configuration, populate, habit-note, scoring).

## Development

```bash
uv run pytest                             # offline test suite
uv run main.py doctor                     # devenv scaffold health check
```
