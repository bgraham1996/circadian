"""An in-memory sink, for tests and dry runs. Nothing leaves the process."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime

from app.data_models.habit import Task

from .base import Completion, SinkError, require_ids


@dataclass(frozen=True)
class MemorySettings:
    """`sinks: memory:` has no settings."""


class MemorySink:
    name = "memory"

    def __init__(self, settings: MemorySettings | None = None) -> None:
        self.settings = settings or MemorySettings()
        self.sent: dict[date, dict[int, Task]] = {}
        self._completions: dict[int, Completion] = {}
        self._shown_at: dict[int, datetime] = {}

    def send(self, day: date, tasks: Sequence[Task]) -> dict[int, str]:
        require_ids(tasks)
        page = self.sent.setdefault(day, {})
        for task in tasks:
            page[task.id] = task
        return {task.id: f"memory:{day.isoformat()}:{task.id}" for task in tasks}

    def collect(self, since: datetime | None = None) -> list[Completion]:
        done = sorted(self._completions.values(), key=lambda c: (c.completed_at, c.task_id))
        return [c for c in done if since is None or c.completed_at >= since]

    def check(self) -> list[str]:
        return []

    def shown_open(self, since: datetime | None = None) -> dict[int, datetime]:
        """Sent tasks that aren't ticked, with when they were last unticked (or sent)."""
        sent = {tid for page in self.sent.values() for tid in page}
        return {tid: self._shown_at.get(tid, datetime.min.replace(tzinfo=UTC))
                for tid in sorted(sent - set(self._completions))}

    # --- test helpers: play the part of the user ticking a box ------------------

    def tick(self, task_id: int, at: datetime, minutes: int | None = None) -> None:
        if not any(task_id in page for page in self.sent.values()):
            raise SinkError(f"task {task_id} was never sent to this sink")
        self._completions[task_id] = Completion(task_id, at, minutes)

    def untick(self, task_id: int, at: datetime | None = None) -> None:
        self._completions.pop(task_id, None)
        if at is not None:
            self._shown_at[task_id] = at
