---
FileType: 🚥 Dev Item
Type: Feature
Status: Planned
Priority: 🟡
Bucket: infra
Cycle: "1"
DependsOn: 
StartDate: 
EndDate: 
tags: [infra, config]
---
# Summary
Fill in the `libs/config/` stubs (`config.py`, `config_service.py`): one place that finds, reads and validates circadia's settings, so the database path, the templates folder and the sink settings aren't hard-coded.

# Development Plan
- [ ] `config.py`: a frozen `Settings` dataclass with defaults:
  ```toml
  [circadia]
  db_path = "~/.local/share/circadia/circadia.db"
  templates_dir = "~/.config/circadia/habits"
  week_starts_on = "mon"
  sinks = ["obsidian"]          # where populate sends tasks

  [sinks.obsidian]
  vault_path = "~/Vaults/Immrama/Immrama"   # the Immrama vault
  note_path = "Habits/{date}.md"            # its own note per day, in the vault's Habits/ folder
  ```
- [ ] `config_service.py`: find the file (`$CIRCADIA_CONFIG`, then `~/.config/circadia/config.toml`), parse with stdlib `tomllib`, apply defaults, reject unknown keys and bad types with a message naming the key.
- [ ] Keep the lib generic (no habit logic): the app declares its keys; each sink declares its own `[sinks.<name>]` section.
- [ ] `circadia config` (in [[CLI v1]]) prints the effective settings and where they came from.
- [ ] Tests: defaults, overrides, unknown key, bad type, env var path.

# Decisions
- **TOML, read-only.** circadia never writes the config file.
- The first draft's `day_starts_at` is dropped: a task's day is the day it was created for.

# Dependencies
##### Depends on
- Nothing. This can start now.
##### Requires
- stdlib `tomllib`

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
- [[SQLite schema and repository]]
- [[Obsidian sink - daily habit note]]
