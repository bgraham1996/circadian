"""Writing Obsidian notes safely. Stdlib only, no app logic.

    vault = Vault("~/Vaults/Immrama/Immrama")
    path = vault.resolve("Habits/H-2026-12-18.md")     # refuses anything outside the vault
    text = replace_block(old_text, body, START, END)    # only the marked block changes
    changed = write_note(path, text)                    # atomic; skipped if unchanged

Writes go to a temp file in the same folder and are renamed into place, so
Obsidian (or a sync tool) never sees a half-written note. An unchanged note is
not rewritten, so its modification time keeps meaning "last edited".
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from .reader import BlockError, find_block


class VaultError(ValueError):
    pass


class Vault:
    def __init__(self, path: str | Path) -> None:
        self.root = Path(path).expanduser()

    def check(self) -> list[str]:
        if not self.root.is_dir():
            return [f"{self.root} isn't a folder"]
        if not (self.root / ".obsidian").is_dir():
            return [f"{self.root} has no .obsidian/ folder, so it isn't a vault"]
        return []

    def resolve(self, relative: str) -> Path:
        """The absolute path of a note inside the vault; raises VaultError if it would escape."""
        rel = Path(relative)
        if rel.is_absolute():
            raise VaultError(f"note path must be relative to the vault, got {relative!r}")
        root = self.root.resolve()
        path = (root / rel).resolve()
        if not path.is_relative_to(root):
            raise VaultError(f"{relative!r} resolves outside the vault ({path})")
        return path

    def relative(self, path: Path) -> str:
        return path.resolve().relative_to(self.root.resolve()).as_posix()


def read_note(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


def replace_block(text: str, body: str, start_marker: str, end_marker: str) -> str:
    """Put `body` between the markers, leaving everything else as it was.

    If the note has no block yet, one is appended at the end. Raises BlockError
    if the markers are malformed rather than guessing.
    """
    if body and not body.endswith("\n"):
        body += "\n"
    span = find_block(text, start_marker, end_marker)
    if span is None:
        sep = "" if not text or text.endswith("\n\n") else ("\n" if text.endswith("\n") else "\n\n")
        return f"{text}{sep}{start_marker}\n{body}{end_marker}\n"
    return text[:span.start] + body + text[span.end:]


def write_note(path: Path, text: str) -> bool:
    """Atomically write `text` to `path` (the folder must exist). Returns False if unchanged."""
    if read_note(path) == text:
        return False
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return True


__all__ = ["BlockError", "Vault", "VaultError", "read_note", "replace_block", "write_note"]
