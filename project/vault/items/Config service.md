---
FileType: 🚥 Dev Item
Type: Feature
Status: Done
Priority: 🟡
Bucket: infra
Cycle: "1"
DependsOn: 
StartDate: 2026-12-18
EndDate: 2026-12-18
tags: [infra, config]
---
# Summary
Fill in the `libs/config/` stubs (`config.py`, `config_service.py`): one place that finds, reads and validates circadia's settings, so the database path, the templates folder and the sink settings aren't hard-coded.

# Development Plan
- [x] `config.py`: a frozen `Settings` dataclass with defaults:
  ```yaml
  circadia:
    db_path: ~/.local/share/circadia/circadia.db
    templates_dir: ~/.config/circadia/habits
    week_starts_on: mon
    sinks: [obsidian]                 # where populate sends tasks

  sinks:
    obsidian:
      vault_path: ~/Vaults/Immrama/Immrama   # the Immrama vault
      note_path: Habits/{date}.md            # its own note per day, in the vault's Habits/ folder
  ```
- [x] `config_service.py`: find the file (`$CIRCADIA_CONFIG`, then `~/.config/circadia/config.yaml`), parse ~~with stdlib `tomllib`~~ as YAML (PyYAML `safe_load`), apply defaults, reject unknown keys and bad types with a message naming the key.
- [x] Keep the lib generic (no habit logic): the app declares its keys; each sink declares its own `[sinks.<name>]` section.
- [x] `circadia config` (in [[CLI v1]]) prints the effective settings and where they came from. *(2026-12-18: built in `app/cli.py` on `cycle-1/cli`, with sink health too.)*
- [x] Tests: defaults, overrides, unknown key, bad type, env var path.

# Decisions
- ~~**TOML, read-only.**~~ **YAML, read-only** (Ben, 2026-12-18: easier to edit than TOML; PyYAML added as a dependency). circadia never writes the config file.
- **The defaults ship as `app/config.default.yaml`**, a commented copy-and-edit file; a test checks it matches the code's defaults and lists every key.
- The first draft's `day_starts_at` is dropped: a task's day is the day it was created for.

# Progress
- **2026-12-18:** built on branch `cycle-1/config-and-sinks`; doc at [[configuration]]. Split as planned, but the app's keys live in the app, not the lib:
  - `libs/config/config.py`: generic `build_section(cls, raw, name, problems)` builds a frozen dataclass from a dict (str/int/float/bool/Path/tuple fields, `choices` metadata, `~` expanded), collecting problems that name the dotted key. `Section.from_file` records which keys the file set.
  - `libs/config/config_service.py`: `find_config_file(env_var, default_path)` and `read_yaml(path)` (empty file → all defaults; bad YAML reports line/column).
  - `app/settings.py`: `CircadiaSettings` (the keys above), `Settings` (core + every registered sink's section, source file, `explain()` for `circadia config`), `load_settings()`.
  - Sink sections are declared by each sink (`ObsidianSettings`, `MemorySettings`) and found through the sink registry.
- Left for [[CLI v1]]: the `circadia config` command itself (`Settings.explain()` is ready for it).

- Merged into `master` 2026-12-18.

# Dependencies
##### Depends on
- Nothing. This can start now.
##### Requires
- PyYAML

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
- [[SQLite schema and repository]]
- [[Obsidian sink - daily habit note]]
