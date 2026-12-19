"""Score entries ("score used" / adjustments) and the run log, in SQLite."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from .db import from_utc, to_utc


class EntryKind(StrEnum):
    USED = "used"  # spending score: points are negative
    ADJUST = "adjust"  # a manual correction, either sign


@dataclass(frozen=True)
class ScoreEntry:
    at: datetime
    kind: EntryKind
    points: int
    note: str = ""
    id: int | None = None


class ScoreRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def add_entry(self, kind: EntryKind, points: int, at: datetime, note: str = "") -> ScoreEntry:
        kind = EntryKind(kind)
        if kind is EntryKind.USED and points > 0:
            raise ValueError("'used' entries spend score, so their points must be negative (or 0)")
        cur = self.conn.execute(
            "INSERT INTO score_entries (at_utc, kind, points, note) VALUES (?, ?, ?, ?)",
            (to_utc(at), kind.value, points, note),
        )
        self.conn.commit()
        return ScoreEntry(from_utc(to_utc(at)), kind, points, note, cur.lastrowid)

    def list(self, since: datetime | None = None, until: datetime | None = None) -> list[ScoreEntry]:
        where, params = [], []
        if since is not None:
            where.append("at_utc >= ?")
            params.append(to_utc(since))
        if until is not None:
            where.append("at_utc < ?")
            params.append(to_utc(until))
        sql = "SELECT id, at_utc, kind, points, note FROM score_entries"
        if where:
            sql += " WHERE " + " AND ".join(where)
        rows = self.conn.execute(sql + " ORDER BY at_utc, id", params)
        return [ScoreEntry(from_utc(r["at_utc"]), EntryKind(r["kind"]), r["points"], r["note"], r["id"]) for r in rows]

    def total(self, until: datetime | None = None) -> int:
        return sum(e.points for e in self.list(until=until))


@dataclass(frozen=True)
class Run:
    kind: str
    started_at: datetime
    finished_at: datetime | None = None
    created: int = 0
    sent: int = 0
    collected: int = 0
    missed: int = 0
    errors: tuple[str, ...] = field(default_factory=tuple)
    id: int | None = None


class RunRepository:
    """Audit log of populate/collect runs; populate uses the last run to know how far to catch up."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def record(self, run: Run) -> Run:
        cur = self.conn.execute(
            "INSERT INTO runs (kind, started_at_utc, finished_at_utc, created, sent, collected, missed, errors)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run.kind, to_utc(run.started_at), to_utc(run.finished_at) if run.finished_at else None,
                run.created, run.sent, run.collected, run.missed, json.dumps(list(run.errors)),
            ),
        )
        self.conn.commit()
        return self._get(cur.lastrowid)

    def last(self, kind: str) -> Run | None:
        row = self.conn.execute(
            "SELECT * FROM runs WHERE kind = ? ORDER BY started_at_utc DESC, id DESC LIMIT 1", (kind,)
        ).fetchone()
        return _row_to_run(row) if row else None

    def recent(self, limit: int = 10) -> list[Run]:
        """The newest `limit` runs of any kind, newest first."""
        rows = self.conn.execute(
            "SELECT * FROM runs ORDER BY started_at_utc DESC, id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [_row_to_run(r) for r in rows]

    def _get(self, run_id: int) -> Run:
        return _row_to_run(self.conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone())


def _row_to_run(r: sqlite3.Row) -> Run:
    return Run(
        kind=r["kind"],
        started_at=from_utc(r["started_at_utc"]),
        finished_at=from_utc(r["finished_at_utc"]),
        created=r["created"],
        sent=r["sent"],
        collected=r["collected"],
        missed=r["missed"],
        errors=tuple(json.loads(r["errors"])),
        id=r["id"],
    )
