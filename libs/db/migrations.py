"""Numbered SQL migrations for SQLite. Stdlib only.

    applied = migrate(conn, Path("app/migrations"))   # -> versions applied this call

Files are named `NNN_description.sql` (e.g. `001_init.sql`) and applied in
order, each in its own transaction together with its `schema_version` row, so
a failing migration leaves the database as it was. Already-applied versions are
skipped; running `migrate` again is a no-op.
"""

from __future__ import annotations

import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

_NAME = re.compile(r"^(\d{3})_([a-z0-9_]+)\.sql$")


class MigrationError(RuntimeError):
    pass


def discover(directory: Path) -> list[tuple[int, str, Path]]:
    """(version, name, path) for each migration file, sorted; rejects bad names and duplicates."""
    found: dict[int, tuple[int, str, Path]] = {}
    for path in sorted(Path(directory).glob("*.sql")):
        m = _NAME.match(path.name)
        if not m:
            raise MigrationError(f"migration file {path.name!r} isn't named NNN_description.sql")
        version = int(m[1])
        if version in found:
            raise MigrationError(f"two migrations share version {version:03d}: {found[version][2].name}, {path.name}")
        found[version] = (version, m[2], path)
    return [found[v] for v in sorted(found)]


def current_version(conn: sqlite3.Connection) -> int:
    _ensure_table(conn)
    row = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
    return row[0] or 0


def migrate(conn: sqlite3.Connection, directory: Path) -> list[int]:
    """Apply every migration newer than the database's version. Returns those applied."""
    _ensure_table(conn)
    done = {r[0] for r in conn.execute("SELECT version FROM schema_version")}
    applied: list[int] = []
    for version, name, path in discover(directory):
        if version in done:
            continue
        sql = path.read_text(encoding="utf-8")
        stamp = datetime.now(UTC).isoformat(timespec="seconds")
        script = (
            f"BEGIN;\n{sql}\n;\n"
            f"INSERT INTO schema_version (version, name, applied_at_utc) VALUES ({version}, '{name}', '{stamp}');\n"
            "COMMIT;"
        )
        try:
            conn.executescript(script)
        except sqlite3.Error as e:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise MigrationError(f"migration {path.name} failed: {e}") from e
        applied.append(version)
    return applied


def _ensure_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_version ("
        " version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at_utc TEXT NOT NULL)"
    )
    conn.commit()
