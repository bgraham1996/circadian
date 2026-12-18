"""Find and read a YAML config file — the file-handling half of `libs/config`.

    path = find_config_file("APP_CONFIG", Path("~/.config/app/config.yaml"))
    data = read_yaml(path)          # {} when path is None or the file is empty

Lookup order: the environment variable (if set, the file must exist), then the
default path (used only if it exists). No file at all means "all defaults".
Read-only: nothing here ever writes a config file. Uses PyYAML's `safe_load`.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from .config import ConfigError


def find_config_file(
    env_var: str,
    default_path: Path,
    env: Mapping[str, str] | None = None,
) -> Path | None:
    """Return the config file to use, or None if there isn't one."""
    env = os.environ if env is None else env
    override = env.get(env_var, "").strip()
    if override:
        path = Path(override).expanduser()
        if not path.is_file():
            raise ConfigError([f"${env_var} points at {path}, which doesn't exist"])
        return path
    path = Path(default_path).expanduser()
    return path if path.is_file() else None


def read_yaml(path: Path | None) -> dict[str, Any]:
    """Parse a YAML file into a dict; None or an empty file gives {}.

    Bad YAML, or a file whose top level isn't a mapping, raises ConfigError
    with the location.
    """
    if path is None:
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        where = f" (line {mark.line + 1}, column {mark.column + 1})" if mark else ""
        problem = getattr(e, "problem", None) or str(e)
        raise ConfigError([f"not valid YAML{where}: {problem}"], path) from e
    except OSError as e:
        raise ConfigError([f"can't read file: {e}"], path) from e
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ConfigError(["the top level must be a mapping of sections (e.g. 'circadia:')"], path)
    return data
