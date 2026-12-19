---
type: doc
created: 2026-12-18
updated: 2026-12-18
tags: [docs, config]
---

# Configuration

*circadia reads one YAML file, and never writes it. Without a file every setting is a default, and
the defaults already point at the Immrama vault. Code: `app/settings.py` (circadia's keys) on top of
`libs/config/` (generic loading and validation).*

## Where the file is

1. `$CIRCADIA_CONFIG`, if set. The file must exist.
2. Otherwise `~/.config/circadia/config.yaml`, if it exists.
3. Otherwise all defaults.

## Full file, with the defaults

The repo ships this as `app/config.default.yaml` (a test keeps it in step with the code). Copy it to
`~/.config/circadia/config.yaml` and keep only what you change.

```yaml
circadia:
  db_path: ~/.local/share/circadia/circadia.db   # the SQLite database
  templates_dir: ~/.config/circadia/habits       # one JSON file per habit (see [[habit-template-format]])
  week_starts_on: mon                            # mon … sun
  sinks:                                         # where populate sends tasks, in order
    - obsidian

ui:
  theme: circadia                                # the TUI's colours; or terminal: follow the terminal's (see [[tui]])

sinks:
  obsidian:
    vault_path: ~/Vaults/Immrama/Immrama         # must be an Obsidian vault (has .obsidian/)
    note_path: Habits/H-{date}.md                # relative to the vault; {date} → YYYY-MM-DD (e.g. H-2026-12-18.md)
  memory:                                        # in-memory sink for tests/dry runs; no settings
```

`~` is expanded in paths. YAML gotchas:
- Quote a value that **starts** with `{` or contains `: `, e.g. `note_path: "{date}.md"`.
- A bare `~` on its own is YAML for "empty", not your home folder, and is rejected as an error.

## Sinks

A **sink** is where tasks are sent to be actioned, and where completions are read back from.
`circadia.sinks` lists the ones to use; each may have its own section under `sinks:`.

| Sink | Status | Settings |
|---|---|---|
| `obsidian` | writes the daily habit note and reads ticks back (see [[habit-note]]) | `vault_path`, `note_path` |
| `memory` | done (tests and dry runs; nothing leaves the process) | none |

An empty list (`sinks: []`) is allowed: tasks are still recorded in the database.

The Obsidian sink's health check reports a missing vault, a folder that isn't a vault, a `note_path`
without `{date}` (every day would overwrite one note), an absolute path or `..`, a non-`.md` file,
and a note folder that doesn't exist yet.

## Errors

The file is checked strictly, and every problem is reported at once, each naming its key:
unknown sections or keys (typos like `db_pth`), wrong types (`sinks: obsidian` instead of a list),
values outside their choices, and unknown or duplicate sink names.

`circadia config` prints every setting, whether it came from the file or the default, and each sink's
health (see [[cli]]).
