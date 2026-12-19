"""circadia's settings: which keys exist, their defaults, and loading them.

The user edits a YAML file (`app/config.default.yaml` shows every key with its
default). It is found via `$CIRCADIA_CONFIG`, else `~/.config/circadia/config.yaml`;
with neither, everything is a default. circadia never writes the file.

The dataclasses below are the schema: which keys exist, their types and defaults.
A test keeps `config.default.yaml` in step with them.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.data_models.habit import WEEKDAYS
from app.sinks import get_spec, registered
from libs.config import ConfigError, as_dict, build_section, find_config_file, read_yaml

ENV_VAR = "CIRCADIA_CONFIG"
DEFAULT_CONFIG_PATH = Path("~/.config/circadia/config.yaml")
DEFAULTS_FILE = Path(__file__).with_name("config.default.yaml")


@dataclass(frozen=True)
class CircadiaSettings:
    db_path: Path = Path("~/.local/share/circadia/circadia.db")
    templates_dir: Path = Path("~/.config/circadia/habits")
    week_starts_on: str = field(default="mon", metadata={"choices": WEEKDAYS})
    sinks: tuple[str, ...] = ("obsidian",)  # where populate sends tasks, in order


THEMES = ("circadia", "terminal")  # ui.theme values; app/tui.py maps them to Textual themes


@dataclass(frozen=True)
class UISettings:
    theme: str = field(default="circadia", metadata={"choices": THEMES})


@dataclass(frozen=True)
class Settings:
    circadia: CircadiaSettings
    sinks: Mapping[str, Any]  # every registered sink's settings, by name
    source: Path | None = None  # the file read, or None for all defaults
    from_file: frozenset[str] = frozenset()  # dotted keys the file set
    ui: UISettings = UISettings()

    def explain(self) -> list[tuple[str, Any, str]]:
        """(dotted key, value, "file" | "default") for every setting — for `circadia config`."""
        rows: list[tuple[str, Any, str]] = []
        sections = [("circadia", self.circadia), ("ui", self.ui)] + [(f"sinks.{n}", s) for n, s in sorted(self.sinks.items())]
        for prefix, section in sections:
            for key, value in as_dict(section).items():
                dotted = f"{prefix}.{key}"
                rows.append((dotted, value, "file" if dotted in self.from_file else "default"))
        return rows


def settings_from_dict(data: Mapping[str, Any], source: Path | None = None) -> Settings:
    """Validate parsed YAML into Settings; raise ConfigError listing every problem."""
    problems: list[str] = []
    for key in sorted(set(data) - {"circadia", "ui", "sinks"}):
        problems.append(f"unknown section '{key}'" if isinstance(data[key], dict) else f"unknown key '{key}'")

    core = build_section(CircadiaSettings, data.get("circadia"), "circadia", problems)
    from_file = {f"circadia.{k}" for k in core.from_file}
    ui = build_section(UISettings, data.get("ui"), "ui", problems)
    from_file |= {f"ui.{k}" for k in ui.from_file}

    known = set(registered())
    for name in core.value.sinks:
        if name not in known:
            problems.append(f"'circadia.sinks' names unknown sink {name!r} (known: {', '.join(sorted(known))})")
    if len(set(core.value.sinks)) != len(core.value.sinks):
        problems.append("'circadia.sinks' lists a sink more than once")

    raw_sinks = data.get("sinks", {})
    if not isinstance(raw_sinks, dict):
        problems.append("'sinks' must be a mapping of sink names to their settings")
        raw_sinks = {}
    for name in sorted(set(raw_sinks) - known):
        problems.append(f"unknown sink section 'sinks.{name}' (known: {', '.join(sorted(known))})")

    sinks: dict[str, Any] = {}
    for name in sorted(known):
        built = build_section(get_spec(name).settings_cls, raw_sinks.get(name), f"sinks.{name}", problems)
        sinks[name] = built.value
        from_file |= {f"sinks.{name}.{k}" for k in built.from_file}

    if problems:
        raise ConfigError(problems, source)
    return Settings(core.value, sinks, source, frozenset(from_file), ui.value)


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Find, read and validate the config file (or use all defaults)."""
    path = find_config_file(ENV_VAR, DEFAULT_CONFIG_PATH, env)
    return settings_from_dict(read_yaml(path), source=path)
