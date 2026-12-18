"""The Obsidian sink: one habit note per day in a vault folder, written directly.

This file declares its settings and health check now (the sink interface item);
`send` and `collect` are filled in by the "Obsidian sink - daily habit note" and
"Obsidian completions - reading ticks back" dev items.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path, PurePosixPath

from app.data_models.habit import Task

from .base import Completion


@dataclass(frozen=True)
class ObsidianSettings:
    vault_path: Path = Path("~/Vaults/Immrama/Immrama")
    note_path: str = "Habits/H-{date}.md"  # relative to the vault; {date} → YYYY-MM-DD


class ObsidianSink:
    name = "obsidian"

    def __init__(self, settings: ObsidianSettings | None = None) -> None:
        self.settings = settings or ObsidianSettings()

    def note_for(self, day: date) -> Path:
        return self.settings.vault_path / self.settings.note_path.format(date=day.isoformat())

    def send(self, day: date, tasks: Sequence[Task]) -> dict[int, str]:
        raise NotImplementedError("Obsidian sink: see dev item 'Obsidian sink - daily habit note'")

    def collect(self, since: datetime | None = None) -> list[Completion]:
        raise NotImplementedError("Obsidian completions: see dev item 'Obsidian completions - reading ticks back'")

    def check(self) -> list[str]:
        problems: list[str] = []
        vault, note = self.settings.vault_path, self.settings.note_path
        if not vault.is_dir():
            problems.append(f"sinks.obsidian.vault_path: {vault} isn't a folder")
        elif not (vault / ".obsidian").is_dir():
            problems.append(f"sinks.obsidian.vault_path: {vault} has no .obsidian/ folder, so it isn't a vault")

        pure = PurePosixPath(note)
        if "{date}" not in note:
            problems.append("sinks.obsidian.note_path must contain {date}, or every day overwrites one note")
        if pure.is_absolute() or ".." in pure.parts:
            problems.append(f"sinks.obsidian.note_path must be relative and stay inside the vault, got {note!r}")
        elif pure.suffix != ".md":
            problems.append(f"sinks.obsidian.note_path must end in .md, got {note!r}")
        else:
            try:
                example = note.format(date="2000-01-01")
            except (KeyError, IndexError, ValueError):
                problems.append(f"sinks.obsidian.note_path may only use the {{date}} placeholder, got {note!r}")
            else:
                folder = (vault / example).parent
                if vault.is_dir() and not folder.is_dir():
                    problems.append(f"sinks.obsidian.note_path: folder {folder} doesn't exist yet")
        return problems
