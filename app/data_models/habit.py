"""Habit templates and the tasks they produce.

A **template** is a recipe read from a JSON file (format: `project/vault/docs/
habit-template-format.md`). A **task** is one instance of a habit for one date in
one period; it snapshots the template's name and scoring rules when it is made,
so editing a template never changes past tasks or scores.

Stdlib only. Everything is a frozen dataclass; validation lives in one place
(`HabitTemplate.from_dict`) and reports every problem in a file at once.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time
from enum import StrEnum
from pathlib import Path
from typing import Any

FORMAT_VERSION = 1


class Period(StrEnum):
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    QUARTER = "quarter"
    YEAR = "year"


class ScoringMode(StrEnum):
    BINARY = "binary"
    TIMER = "timer"


class TaskStatus(StrEnum):
    OPEN = "open"
    DONE = "done"
    MISSED = "missed"
    SKIPPED = "skipped"


WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_QUARTER_RE = re.compile(r"^m([1-3])-(\d{2})$")
_YEAR_RE = re.compile(r"^(\d{2})-(\d{2})$")

OnEntry = str | int


class TemplateError(ValueError):
    """A template failed validation. `problems` lists every issue found."""

    def __init__(self, problems: list[str], source: Path | None = None):
        self.problems = problems
        self.source = source
        where = f"{source}: " if source else ""
        super().__init__(where + "; ".join(problems))


# --------------------------------------------------------------------------- #
# Template
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Schedule:
    period: Period
    create_at: time = time(0, 0)
    on: tuple[OnEntry, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "create_at": self.create_at.strftime("%H:%M"),
            "period": self.period.value,
            "on": list(self.on),
        }


@dataclass(frozen=True)
class Scoring:
    mode: ScoringMode = ScoringMode.BINARY
    target_minutes: int = 0
    points: int = 1
    streak_length: int = 0
    streak_bonus: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode.value,
            "target_minutes": self.target_minutes,
            "points": self.points,
            "streak_length": self.streak_length,
            "streak_bonus": self.streak_bonus,
        }


@dataclass(frozen=True)
class HabitTemplate:
    id: str
    name: str
    schedule: Schedule
    scoring: Scoring = field(default_factory=Scoring)
    active: bool = True
    tags: tuple[str, ...] = ()
    project_codes: tuple[str, ...] = ()
    source_path: Path | None = field(default=None, compare=False)

    @classmethod
    def from_dict(cls, data: Any, source_path: Path | None = None) -> HabitTemplate:
        """Validate a parsed template; raise `TemplateError` listing every problem."""
        p = _Problems()
        if not isinstance(data, dict):
            raise TemplateError(["template must be a JSON object"], source_path)

        p.unknown_keys(data, _TOP_KEYS, "")
        for key in ("version", "id", "name", "schedule"):
            if key not in data:
                p.add(f"missing required key '{key}'")

        if "version" in data and (not _is_int(data["version"]) or data["version"] != FORMAT_VERSION):
            p.add(f"'version' must be {FORMAT_VERSION}, got {data['version']!r}")

        tid = data.get("id")
        if "id" in data and not (isinstance(tid, str) and _ID_RE.match(tid)):
            p.add(f"'id' must be lowercase-with-dashes (e.g. 'take-vitamins'), got {tid!r}")

        name = data.get("name")
        if "name" in data and not (isinstance(name, str) and name.strip()):
            p.add("'name' must be a non-empty string")

        active = data.get("active", True)
        if not isinstance(active, bool):
            p.add(f"'active' must be true or false, got {active!r}")

        tags = p.str_list(data, "tags")
        codes = p.str_list(data, "project_codes")

        schedule = _parse_schedule(data.get("schedule"), p) if "schedule" in data else None
        scoring = _parse_scoring(data.get("scoring", {}), p)

        if p.problems:
            raise TemplateError(p.problems, source_path)
        assert schedule is not None and scoring is not None
        return cls(
            id=tid,
            name=name.strip(),
            schedule=schedule,
            scoring=scoring,
            active=active,
            tags=tags,
            project_codes=codes,
            source_path=source_path,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": FORMAT_VERSION,
            "id": self.id,
            "name": self.name,
            "active": self.active,
            "tags": list(self.tags),
            "project_codes": list(self.project_codes),
            "schedule": self.schedule.to_dict(),
            "scoring": self.scoring.to_dict(),
        }

    def content_hash(self) -> str:
        """Short hash of the template's content: which version produced a task."""
        canonical = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode()).hexdigest()[:16]

    @classmethod
    def from_file(cls, path: Path) -> HabitTemplate:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise TemplateError([f"not valid JSON (line {e.lineno}, column {e.colno}): {e.msg}"], path) from e
        return cls.from_dict(data, source_path=path)


_TOP_KEYS = {"version", "id", "name", "active", "tags", "project_codes", "schedule", "scoring"}
_SCHEDULE_KEYS = {"create_at", "period", "on"}
_SCORING_KEYS = {"mode", "target_minutes", "points", "streak_length", "streak_bonus"}


class _Problems:
    def __init__(self) -> None:
        self.problems: list[str] = []

    def add(self, msg: str) -> None:
        self.problems.append(msg)

    def unknown_keys(self, data: dict, allowed: set[str], prefix: str) -> None:
        for key in sorted(set(data) - allowed):
            self.add(f"unknown key '{prefix}{key}'")

    def str_list(self, data: dict, key: str) -> tuple[str, ...]:
        value = data.get(key, [])
        if not (isinstance(value, list) and all(isinstance(v, str) for v in value)):
            self.add(f"'{key}' must be a list of strings")
            return ()
        return tuple(value)

    def non_negative_int(self, data: dict, key: str, default: int, prefix: str) -> int:
        value = data.get(key, default)
        if not _is_int(value) or value < 0:
            self.add(f"'{prefix}{key}' must be a whole number >= 0, got {value!r}")
            return default
        return value


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_schedule(raw: Any, p: _Problems) -> Schedule | None:
    if not isinstance(raw, dict):
        p.add("'schedule' must be an object")
        return None
    p.unknown_keys(raw, _SCHEDULE_KEYS, "schedule.")

    create_at = time(0, 0)
    if "create_at" in raw:
        m = _TIME_RE.match(raw["create_at"]) if isinstance(raw["create_at"], str) else None
        if m:
            create_at = time(int(m[1]), int(m[2]))
        else:
            p.add(f"'schedule.create_at' must be 24h 'HH:MM', got {raw['create_at']!r}")

    period: Period | None = None
    if "period" not in raw:
        p.add("missing required key 'schedule.period'")
    else:
        try:
            period = Period(raw["period"])
        except ValueError:
            choices = " | ".join(x.value for x in Period)
            p.add(f"'schedule.period' must be one of {choices}, got {raw['period']!r}")

    on_raw = raw.get("on", [])
    if not isinstance(on_raw, list):
        p.add("'schedule.on' must be a list")
        return None
    if period is None:
        return None
    on = _parse_on(period, on_raw, p)
    return Schedule(period=period, create_at=create_at, on=on)


def _parse_on(period: Period, entries: list, p: _Problems) -> tuple[OnEntry, ...]:
    """Validate and normalise `on` for its period. One task is created per entry."""
    out: list[OnEntry] = []
    for entry in entries:
        norm = _parse_on_entry(period, entry)
        if norm is None:
            p.add(f"'schedule.on' entry {entry!r} doesn't fit period '{period.value}' ({_ON_HINT[period]})")
        elif norm in out:
            p.add(f"'schedule.on' lists {entry!r} more than once")
        else:
            out.append(norm)
    return tuple(out)


_ON_HINT = {
    Period.DAY: "daily habits take no 'on' entries",
    Period.WEEK: "use weekday names: " + ", ".join(WEEKDAYS),
    Period.MONTH: "use day numbers 1-31, or -1 for the last day",
    Period.QUARTER: "use 'm<month of quarter 1-3>-<DD>', e.g. 'm1-15'",
    Period.YEAR: "use 'MM-DD', e.g. '03-21'",
}


def _parse_on_entry(period: Period, entry: Any) -> OnEntry | None:
    if period is Period.DAY:
        return None
    if period is Period.WEEK:
        if isinstance(entry, str) and entry.lower() in WEEKDAYS:
            return entry.lower()
        return None
    if period is Period.MONTH:
        if _is_int(entry) and (1 <= entry <= 31 or entry == -1):
            return entry
        return None
    if period is Period.QUARTER:
        m = _QUARTER_RE.match(entry) if isinstance(entry, str) else None
        if m and 1 <= int(m[2]) <= 31:
            return entry
        return None
    # YEAR: must be a real calendar date (Feb 29 allowed; leap year used to check)
    m = _YEAR_RE.match(entry) if isinstance(entry, str) else None
    if not m:
        return None
    try:
        date(2024, int(m[1]), int(m[2]))
    except ValueError:
        return None
    return entry


def _parse_scoring(raw: Any, p: _Problems) -> Scoring | None:
    if not isinstance(raw, dict):
        p.add("'scoring' must be an object")
        return None
    p.unknown_keys(raw, _SCORING_KEYS, "scoring.")

    mode = ScoringMode.BINARY
    if "mode" in raw:
        try:
            mode = ScoringMode(raw["mode"])
        except ValueError:
            p.add(f"'scoring.mode' must be binary | timer, got {raw['mode']!r}")

    target = p.non_negative_int(raw, "target_minutes", 0, "scoring.")
    if mode is ScoringMode.TIMER and target == 0:
        p.add("timer habits need 'scoring.target_minutes' > 0")
    if mode is ScoringMode.BINARY and target > 0:
        p.add("'scoring.target_minutes' is only for timer habits (set mode to 'timer' or target to 0)")

    return Scoring(
        mode=mode,
        target_minutes=target,
        points=p.non_negative_int(raw, "points", 1, "scoring."),
        streak_length=p.non_negative_int(raw, "streak_length", 0, "scoring."),
        streak_bonus=p.non_negative_int(raw, "streak_bonus", 0, "scoring."),
    )


# --------------------------------------------------------------------------- #
# Loading a folder of templates
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class LoadResult:
    templates: tuple[HabitTemplate, ...]
    errors: tuple[TemplateError, ...]

    @property
    def active(self) -> tuple[HabitTemplate, ...]:
        return tuple(t for t in self.templates if t.active)


def load_templates(directory: Path) -> LoadResult:
    """Read every `*.json` in `directory` (sorted by name, not recursive).

    A bad file is reported in `errors` and skipped; it never stops the others
    loading. A second file reusing an earlier file's `id` is also an error.
    """
    templates: list[HabitTemplate] = []
    errors: list[TemplateError] = []
    seen: dict[str, Path] = {}
    for path in sorted(Path(directory).glob("*.json")):
        try:
            template = HabitTemplate.from_file(path)
        except TemplateError as e:
            errors.append(e)
            continue
        except OSError as e:
            errors.append(TemplateError([f"can't read file: {e}"], path))
            continue
        if template.id in seen:
            errors.append(TemplateError([f"id '{template.id}' is already used by {seen[template.id].name}"], path))
            continue
        seen[template.id] = path
        templates.append(template)
    return LoadResult(tuple(templates), tuple(errors))


# --------------------------------------------------------------------------- #
# Task
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Task:
    """One instance of a habit, for one date in one period.

    `(template_id, period_key, instance)` identifies it uniquely: `period_key` is
    e.g. `2026-12-17`, `2026-W51`, `2026-12`, `2026-Q4` or `2026`, and `instance`
    is the index of its `on` entry (0 when `on` is empty).
    """

    template_id: str
    name: str
    period_key: str
    instance: int
    created_for: date
    expires_at: datetime
    scoring: Scoring
    status: TaskStatus = TaskStatus.OPEN
    completed_at: datetime | None = None
    completed_via: str | None = None  # where it was ticked: a sink name, 'cli', 'tui'
    bonus_awarded: int = 0
    sink: str | None = None
    sink_ref: str | None = None
    template_hash: str = ""  # HabitTemplate.content_hash() of the version that made it
    id: int | None = None  # assigned by the repository

    @classmethod
    def from_template(
        cls,
        template: HabitTemplate,
        period_key: str,
        instance: int,
        *,
        created_for: date,
        expires_at: datetime,
    ) -> Task:
        """Snapshot `template` into a new open task. The schedule engine supplies the dates."""
        return cls(
            template_id=template.id,
            name=template.name,
            period_key=period_key,
            instance=instance,
            created_for=created_for,
            expires_at=expires_at,
            scoring=template.scoring,
            template_hash=template.content_hash(),
        )

    @property
    def points(self) -> int:
        return self.scoring.points

    @property
    def label(self) -> str:
        """How the task is shown, e.g. 'Read (30 min)' for a timer habit."""
        if self.scoring.mode is ScoringMode.TIMER:
            return f"{self.name} ({self.scoring.target_minutes} min)"
        return self.name
