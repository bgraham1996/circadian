"""The sink interface: where tasks are sent to be actioned, and where ticks come back from.

populate and collect only ever talk to `Sink`; they don't know whether tasks go to
an Obsidian note, another api, or (in tests) memory. Each sink has its own settings
section, `sinks.<name>` in the config, declared alongside it and wired up in `registry.py`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol, runtime_checkable

from app.data_models.habit import Task


@dataclass(frozen=True)
class Completion:
    """A sink's report that a task was done."""

    task_id: int
    completed_at: datetime
    minutes: int | None = None  # for timer habits, if the sink knows it


class SinkError(RuntimeError):
    """A sink couldn't do what was asked (bad config, unreachable, malformed data)."""


@runtime_checkable
class Sink(Protocol):
    name: str

    def send(self, day: date, tasks: Sequence[Task]) -> dict[int, str]:
        """Publish `day`'s tasks (create or update). Returns task id → sink reference.

        Every task must already be stored (`task.id` set). Sending the same tasks
        again must be safe: it updates rather than duplicates.
        """
        ...

    def collect(self, since: datetime | None = None) -> list[Completion]:
        """Report tasks completed in the sink (all of them, or those at/after `since`)."""
        ...

    def check(self) -> list[str]:
        """Config/health problems, as human-readable lines. Empty means healthy."""
        ...


def require_ids(tasks: Sequence[Task]) -> None:
    missing = [t.name for t in tasks if t.id is None]
    if missing:
        raise SinkError(f"tasks must be stored before they're sent (no id): {', '.join(missing)}")
