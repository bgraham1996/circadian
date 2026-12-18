"""Opening circadia's database, and the time conversions every repository shares."""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path

from libs.db import connect, migrate

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


def open_db(path: str | Path = ":memory:") -> sqlite3.Connection:
    """Open (creating the folder if needed) and bring the schema up to date."""
    if str(path) != ":memory:":
        Path(path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        path = Path(path).expanduser()
    conn = connect(path)
    migrate(conn, MIGRATIONS)
    return conn


def to_utc(dt: datetime) -> str:
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"datetimes stored in the database must be timezone-aware, got {dt!r}")
    return dt.astimezone(UTC).isoformat(timespec="seconds")


def from_utc(text: str | None) -> datetime | None:
    return None if text is None else datetime.fromisoformat(text).astimezone(UTC)


def to_date(d: date) -> str:
    return d.isoformat()
