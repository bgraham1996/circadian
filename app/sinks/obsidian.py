"""The Obsidian sink: one habit note per day in a vault folder, written directly.

`send(day, tasks)` writes `note_path` (e.g. `Habits/H-2026-12-18.md`) with the
tasks as a checklist inside a marked block. Only the block is circadia's: the
frontmatter and anything you write around the block are left alone after the
note is created. Each line carries its task id (`<!-- task:142 -->`, hidden in
reading view) so ticks can be read back reliably.

Updating an existing note:
- a line you've ticked is kept exactly as written (including anything a plugin
  appended, e.g. the Tasks plugin's done date) until collect reads it
- a task done elsewhere (CLI/TUI) is written ticked, so the note matches the db
- a ticked line whose task is no longer sent is kept, so no tick is lost;
  an unticked one is dropped
- lines you add inside the block without a task id are kept, after the tasks

The layout is a placeholder until the note template item: `render_line`,
`render_new_note` and `render_block` are the only functions that decide it.
`collect` is filled in by "Obsidian completions - reading ticks back".
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path, PurePosixPath

from app.data_models.habit import Task, TaskStatus
from libs.apis.obsidian import (
    BlockError,
    ChecklistItem,
    Vault,
    VaultError,
    parse_checklist,
    read_block,
    read_note,
    replace_block,
    write_note,
)

from .base import Completion, SinkError

START = "<!-- circadia:start -->"
END = "<!-- circadia:end -->"
TASK_ID = re.compile(r"<!--\s*task:(\d+)\s*-->")


@dataclass(frozen=True)
class ObsidianSettings:
    vault_path: Path = Path("~/Vaults/Immrama/Immrama")
    note_path: str = "Habits/H-{date}.md"  # relative to the vault; {date} → YYYY-MM-DD


class ObsidianSink:
    name = "obsidian"

    def __init__(self, settings: ObsidianSettings | None = None) -> None:
        self.settings = settings or ObsidianSettings()
        self.vault = Vault(self.settings.vault_path)

    def note_ref(self, day: date) -> str:
        """The note's path relative to the vault, e.g. `Habits/H-2026-12-18.md` (the tasks' sink_ref)."""
        return self.settings.note_path.format(date=day.isoformat())

    def note_for(self, day: date) -> Path:
        return self.settings.vault_path / self.note_ref(day)

    # --- Sink protocol --------------------------------------------------------

    def send(self, day: date, tasks: Sequence[Task]) -> dict[int, str]:
        missing = [t.name for t in tasks if t.id is None]
        if missing:
            raise SinkError(f"tasks must be stored before they're sent (no id): {', '.join(missing)}")
        problems = self.check()
        if problems:
            raise SinkError("; ".join(problems))
        ref, text = self.preview(day, tasks)
        if text is not None:
            write_note(self._path(ref), text)
        return {t.id: ref for t in tasks}

    def collect(self, since: datetime | None = None) -> list[Completion]:
        raise NotImplementedError("Obsidian completions: see dev item 'Obsidian completions - reading ticks back'")

    def check(self) -> list[str]:
        problems = [f"sinks.obsidian.vault_path: {p}" for p in self.vault.check()]
        vault, note = self.settings.vault_path, self.settings.note_path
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

    # --- rendering ------------------------------------------------------------

    def preview(self, day: date, tasks: Sequence[Task]) -> tuple[str, str | None]:
        """(note path relative to the vault, full text it would have). Text is None if nothing would be written.

        Writes nothing, so populate's dry run can show it. Tasks without an id
        (not stored yet, in a dry run) are shown with `task:new`.
        """
        ref = self.note_ref(day)
        try:
            old = read_note(self._path(ref))
        except VaultError as e:
            raise SinkError(str(e)) from e
        if old is None:
            return ref, (render_new_note(day, render_block(tasks, None)) if tasks else None)
        try:
            body = render_block(tasks, read_block(old, START, END))
            return ref, replace_block(old, body, START, END)
        except BlockError as e:
            raise SinkError(f"{ref}: {e}; fix the circadia markers by hand") from e

    def _path(self, ref: str) -> Path:
        try:
            return self.vault.resolve(ref)
        except VaultError as e:
            raise SinkError(str(e)) from e


# --------------------------------------------------------------------------- #
# Layout (placeholder until the note template item)
# --------------------------------------------------------------------------- #

_PERIOD_WORD = [
    (re.compile(r"^\d{4}-\d{2}-\d{2}$"), ""),
    (re.compile(r"^\d{4}-W\d{2}$"), "this week"),
    (re.compile(r"^\d{4}-\d{2}$"), "this month"),
    (re.compile(r"^\d{4}-Q\d$"), "this quarter"),
    (re.compile(r"^\d{4}$"), "this year"),
]


def _period_word(period_key: str) -> str:
    for pattern, word in _PERIOD_WORD:
        if pattern.match(period_key):
            return word
    return ""


def render_line(task: Task) -> str:
    box = "x" if task.status is TaskStatus.DONE else " "
    word = _period_word(task.period_key)
    # longer-period tasks stay on each day's note until done, so say which one it is
    since = f"{task.created_for.strftime('%a')} {task.created_for.day} {task.created_for.strftime('%b')}"
    label = f"{task.label} ({word}, from {since})" if word else task.label
    return f"- [{box}] {label} <!-- task:{task.id if task.id is not None else 'new'} -->"


def render_new_note(day: date, block_body: str) -> str:
    return (
        "---\n"
        "type: habits\n"
        f"date: {day.isoformat()}\n"
        "created_by: circadia\n"
        "---\n"
        f"# Habits — {day.strftime('%a')} {day.day} {day.strftime('%b')}\n"
        "\n"
        f"{START}\n{block_body}{END}\n"
    )


def _order(task: Task) -> tuple:
    # today's daily habits first, then the longer-period ones; each by date then name
    return (_period_word(task.period_key) != "", task.created_for, task.name.lower(), task.instance)


def render_block(tasks: Sequence[Task], existing_body: str | None) -> str:
    """The block's new body: the tasks' lines, merged with what's already in the note."""
    by_id: dict[int, ChecklistItem] = {}
    extra: list[str] = []  # hand-written lines (no task id), kept in order
    for item in parse_checklist(existing_body or ""):
        line = item.line if isinstance(item, ChecklistItem) else item
        m = TASK_ID.search(line) if isinstance(item, ChecklistItem) else None
        if m:
            by_id[int(m[1])] = item
        elif line.strip():
            extra.append(line)

    lines: list[str] = []
    sent: set[int] = set()
    for task in sorted(tasks, key=_order):
        old = by_id.get(task.id) if task.id is not None else None
        lines.append(old.line if old is not None and old.status != " " else render_line(task))
        if task.id is not None:
            sent.add(task.id)
    # ticked lines for tasks no longer sent stay until collect has read them
    lines += [item.line for tid, item in by_id.items() if tid not in sent and item.status != " "]
    lines += extra
    return "".join(f"{line}\n" for line in lines)
