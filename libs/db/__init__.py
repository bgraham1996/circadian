"""db — database building blocks.

Seed implementation: a zero-config SQLite helper (`sqlite.py`) and numbered SQL
migrations (`migrations.py`). Add a Postgres helper here when a project needs one.
"""

from .migrations import MigrationError, current_version, migrate
from .sqlite import SQLite, connect

__all__ = ["MigrationError", "SQLite", "connect", "current_version", "migrate"]
