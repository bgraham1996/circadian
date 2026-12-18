"""Tasks in SQLite. The rest of circadia goes through `TaskRepository`, never SQL."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime

from app.data_models.habit import Scoring, ScoringMode, Task, TaskStatus

from .db import from_utc, to_date, to_utc

_COLUMNS = (
    "id, template_id, name, period_key, instance, created_for, expires_at_utc, scoring, "
    "template_hash, status, completed_at_utc, completed_via, bonus_awarded, sink, sink_ref"
)


class TaskStateError(RuntimeError):
    """A status change that isn't allowed (e.g. marking a done task missed)."""


class TaskRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    # --- create -------------------------------------------------------------

    def create_if_absent(self, task: Task, now: datetime) -> tuple[Task, bool]:
        """Insert `task` unless one with its (template, period, instance) exists.

        Returns (the stored task, whether it was created). An existing task is
        returned unchanged: templates aren't live, so a later edit never alters it.
        """
        cur = self.conn.execute(
            "INSERT INTO tasks (template_id, name, period_key, instance, created_for, created_at_utc,"
            " expires_at_utc, points, scoring, template_hash, status, completed_at_utc, bonus_awarded,"
            " sink, sink_ref)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT (template_id, period_key, instance) DO NOTHING",
            (
                task.template_id, task.name, task.period_key, task.instance, to_date(task.created_for),
                to_utc(now), to_utc(task.expires_at), task.points, json.dumps(task.scoring.to_dict()),
                task.template_hash, task.status.value,
                to_utc(task.completed_at) if task.completed_at else None,
                task.bonus_awarded, task.sink, task.sink_ref,
            ),
        )
        self.conn.commit()
        if cur.rowcount == 1:
            return self._require(cur.lastrowid), True
        existing = self.find(task.template_id, task.period_key, task.instance)
        assert existing is not None
        return existing, False

    # --- read ---------------------------------------------------------------

    def get(self, task_id: int) -> Task | None:
        row = self.conn.execute(f"SELECT {_COLUMNS} FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return _row_to_task(row) if row else None

    def find(self, template_id: str, period_key: str, instance: int) -> Task | None:
        row = self.conn.execute(
            f"SELECT {_COLUMNS} FROM tasks WHERE template_id = ? AND period_key = ? AND instance = ?",
            (template_id, period_key, instance),
        ).fetchone()
        return _row_to_task(row) if row else None

    def list(
        self,
        *,
        day: date | None = None,
        period_key: str | None = None,
        status: TaskStatus | None = None,
        template_id: str | None = None,
    ) -> list[Task]:
        """Tasks matching every filter given, oldest first."""
        where, params = [], []
        if day is not None:
            where.append("created_for = ?")
            params.append(to_date(day))
        if period_key is not None:
            where.append("period_key = ?")
            params.append(period_key)
        if status is not None:
            where.append("status = ?")
            params.append(TaskStatus(status).value)
        if template_id is not None:
            where.append("template_id = ?")
            params.append(template_id)
        sql = f"SELECT {_COLUMNS} FROM tasks"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY created_for, template_id, instance"
        return [_row_to_task(r) for r in self.conn.execute(sql, params)]

    def overdue(self, now: datetime) -> list[Task]:
        """Open tasks whose expiry has passed: populate marks these missed."""
        rows = self.conn.execute(
            f"SELECT {_COLUMNS} FROM tasks WHERE status = 'open' AND expires_at_utc <= ?"
            " ORDER BY expires_at_utc, id",
            (to_utc(now),),
        )
        return [_row_to_task(r) for r in rows]

    def live(self, now: datetime) -> list[Task]:
        """Open or done tasks that haven't expired: what the sinks should be showing now."""
        rows = self.conn.execute(
            f"SELECT {_COLUMNS} FROM tasks WHERE status IN ('open', 'done') AND expires_at_utc > ?"
            " ORDER BY created_for, template_id, instance",
            (to_utc(now),),
        )
        return [_row_to_task(r) for r in rows]

    def has_any(self, template_id: str) -> bool:
        row = self.conn.execute("SELECT 1 FROM tasks WHERE template_id = ? LIMIT 1", (template_id,)).fetchone()
        return row is not None

    # --- update -------------------------------------------------------------

    def mark_done(self, task_id: int, completed_at: datetime, bonus: int = 0, via: str | None = None) -> Task:
        """open/missed → done. Marking a done task done again changes nothing."""
        task = self._require(task_id)
        if task.status is TaskStatus.DONE:
            return task
        if task.status is TaskStatus.SKIPPED:
            raise TaskStateError(f"task {task_id} was skipped; it can't be marked done")
        self.conn.execute(
            "UPDATE tasks SET status = 'done', completed_at_utc = ?, bonus_awarded = ?, completed_via = ?"
            " WHERE id = ?",
            (to_utc(completed_at), bonus, via, task_id),
        )
        self.conn.commit()
        return self._require(task_id)

    def undo_done(self, task_id: int, now: datetime) -> Task:
        """done → open (or missed, if it has expired by `now`), clearing the completion and bonus."""
        task = self._require(task_id)
        if task.status is not TaskStatus.DONE:
            raise TaskStateError(f"task {task_id} is {task.status.value}, not done; nothing to undo")
        status = "missed" if now >= task.expires_at else "open"
        self.conn.execute(
            "UPDATE tasks SET status = ?, completed_at_utc = NULL, completed_via = NULL, bonus_awarded = 0"
            " WHERE id = ?",
            (status, task_id),
        )
        self.conn.commit()
        return self._require(task_id)

    def mark_missed(self, task_id: int) -> Task:
        """open → missed. Already-missed is a no-op; done/skipped can't become missed."""
        task = self._require(task_id)
        if task.status is TaskStatus.MISSED:
            return task
        if task.status is not TaskStatus.OPEN:
            raise TaskStateError(f"task {task_id} is {task.status.value}; only open tasks can be missed")
        self.conn.execute("UPDATE tasks SET status = 'missed' WHERE id = ?", (task_id,))
        self.conn.commit()
        return self._require(task_id)

    def set_sink_ref(self, task_id: int, sink: str, sink_ref: str) -> Task:
        self._require(task_id)
        self.conn.execute("UPDATE tasks SET sink = ?, sink_ref = ? WHERE id = ?", (sink, sink_ref, task_id))
        self.conn.commit()
        return self._require(task_id)

    def _require(self, task_id: int) -> Task:
        task = self.get(task_id)
        if task is None:
            raise KeyError(f"no task with id {task_id}")
        return task


def _row_to_task(row: sqlite3.Row) -> Task:
    s = json.loads(row["scoring"])
    return Task(
        id=row["id"],
        template_id=row["template_id"],
        name=row["name"],
        period_key=row["period_key"],
        instance=row["instance"],
        created_for=date.fromisoformat(row["created_for"]),
        expires_at=from_utc(row["expires_at_utc"]),
        scoring=Scoring(
            mode=ScoringMode(s["mode"]),
            target_minutes=s["target_minutes"],
            points=s["points"],
            streak_length=s["streak_length"],
            streak_bonus=s["streak_bonus"],
        ),
        template_hash=row["template_hash"],
        status=TaskStatus(row["status"]),
        completed_at=from_utc(row["completed_at_utc"]),
        completed_via=row["completed_via"],
        bonus_awarded=row["bonus_awarded"],
        sink=row["sink"],
        sink_ref=row["sink_ref"],
    )
