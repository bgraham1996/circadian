"""Typed config sections built from plain dicts — the generic half of `libs/config`.

An app declares each section of its config as a frozen dataclass with defaults:

    @dataclass(frozen=True)
    class AppSettings:
        db_path: Path = Path("~/.local/share/app/app.db")
        week_starts_on: str = field(default="mon", metadata={"choices": ("mon", "sun")})
        sinks: tuple[str, ...] = ("obsidian",)

`build_section(AppSettings, raw, "app")` returns an instance with the file's
values over the defaults. Unknown keys and wrong types are collected as problems
naming the dotted key (`app.db_path`), so a bad file reports everything at once.

Supported field types: `str`, `int`, `float`, `bool`, `Path` (with `~` expanded),
and `tuple[str, ...]` / `tuple[int, ...]` (from YAML lists). Stdlib only.
"""

from __future__ import annotations

import dataclasses
import typing
from pathlib import Path
from typing import Any, TypeVar

T = TypeVar("T")


class ConfigError(ValueError):
    """The config is invalid. `problems` lists every issue found."""

    def __init__(self, problems: list[str], source: Path | None = None):
        self.problems = list(problems)
        self.source = source
        where = f"{source}: " if source else ""
        super().__init__(where + "; ".join(self.problems))


@dataclasses.dataclass(frozen=True)
class Section(typing.Generic[T]):
    """A built section plus which of its keys came from the file (the rest are defaults)."""

    value: T
    from_file: frozenset[str]


def build_section(cls: type[T], raw: Any, name: str, problems: list[str]) -> Section[T]:
    """Build `cls` from `raw` (a dict, or None for all defaults), appending problems.

    On problems the offending keys fall back to their defaults, so callers can
    keep validating other sections and raise once at the end.
    """
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        problems.append(f"'{name}' must be a mapping of settings")
        raw = {}

    hints = typing.get_type_hints(cls)
    fields = {f.name: f for f in dataclasses.fields(cls)}
    for key in sorted(set(raw) - set(fields)):
        problems.append(f"unknown key '{name}.{key}'")

    values: dict[str, Any] = {}
    seen: set[str] = set()
    for fname, f in fields.items():
        if fname in raw:
            ok, value = _coerce(raw[fname], hints[fname])
            choices = f.metadata.get("choices")
            if not ok:
                problems.append(f"'{name}.{fname}' must be {_describe(hints[fname])}, got {raw[fname]!r}")
            elif choices is not None and not _in_choices(value, choices):
                problems.append(f"'{name}.{fname}' must be one of {', '.join(map(str, choices))}, got {raw[fname]!r}")
            else:
                values[fname] = value
                seen.add(fname)
                continue
        if hints[fname] is Path:  # defaults (and rejected values) get ~ expanded too
            values[fname] = _default(f).expanduser()
    return Section(cls(**values), frozenset(seen))


def as_dict(obj: Any) -> dict[str, Any]:
    """A section as plain YAML-ish values (Paths as strings, tuples as lists)."""
    out: dict[str, Any] = {}
    for f in dataclasses.fields(obj):
        v = getattr(obj, f.name)
        out[f.name] = str(v) if isinstance(v, Path) else list(v) if isinstance(v, tuple) else v
    return out


def _default(f: dataclasses.Field) -> Any:
    if f.default is not dataclasses.MISSING:
        return f.default
    if f.default_factory is not dataclasses.MISSING:
        return f.default_factory()
    raise TypeError(f"config field '{f.name}' needs a default")


def _in_choices(value: Any, choices: Any) -> bool:
    items = value if isinstance(value, tuple) else (value,)
    return all(v in choices for v in items)


def _coerce(value: Any, tp: Any) -> tuple[bool, Any]:
    if tp is bool:
        return isinstance(value, bool), value
    if tp is int:
        return isinstance(value, int) and not isinstance(value, bool), value
    if tp is float:
        ok = isinstance(value, (int, float)) and not isinstance(value, bool)
        return ok, float(value) if ok else value
    if tp is str:
        return isinstance(value, str), value
    if tp is Path:
        ok = isinstance(value, str) and value.strip() != ""
        return ok, Path(value).expanduser() if ok else value
    if typing.get_origin(tp) is tuple:
        (inner, _ellipsis) = typing.get_args(tp)
        if not isinstance(value, list):
            return False, value
        items = [_coerce(v, inner) for v in value]
        if not all(ok for ok, _ in items):
            return False, value
        return True, tuple(v for _, v in items)
    raise TypeError(f"unsupported config field type: {tp!r}")


def _describe(tp: Any) -> str:
    if typing.get_origin(tp) is tuple:
        inner = typing.get_args(tp)[0]
        return "a list of " + {str: "strings", int: "whole numbers", float: "numbers",
                               bool: "true/false values", Path: "path strings"}.get(inner, repr(inner))
    return {bool: "true or false", int: "a whole number", float: "a number",
            str: "a string", Path: "a path string"}.get(tp, repr(tp))
