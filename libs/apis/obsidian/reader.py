"""Reading Obsidian notes: marked blocks and checklist items. Stdlib only, no app logic.

A **marked block** is the text between two HTML-comment markers, e.g.

    <!-- circadia:start -->
    - [ ] Take vitamins <!-- task:142 -->
    <!-- circadia:end -->

which Obsidian hides in reading view and a tool can own without touching the
rest of the note.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


class BlockError(ValueError):
    """The markers are malformed: missing an end, out of order, or repeated."""


@dataclass(frozen=True)
class BlockSpan:
    start: int  # index just after the start marker's line
    end: int  # index of the start of the end marker's line


def find_block(text: str, start_marker: str, end_marker: str) -> BlockSpan | None:
    """Locate the block's body. None if neither marker is present."""
    starts = _marker_lines(text, start_marker)
    ends = _marker_lines(text, end_marker)
    if not starts and not ends:
        return None
    if len(starts) != 1 or len(ends) != 1:
        raise BlockError(
            f"expected one {start_marker!r} and one {end_marker!r}, found {len(starts)} and {len(ends)}"
        )
    (s0, s1), (e0, _) = starts[0], ends[0]
    if e0 < s1:
        raise BlockError(f"{end_marker!r} comes before {start_marker!r}")
    return BlockSpan(s1, e0)


def read_block(text: str, start_marker: str, end_marker: str) -> str | None:
    span = find_block(text, start_marker, end_marker)
    return None if span is None else text[span.start:span.end]


def _marker_lines(text: str, marker: str) -> list[tuple[int, int]]:
    """(line start, index after the line's newline) for each line that is exactly `marker`."""
    pattern = re.compile(rf"^[ \t]*{re.escape(marker)}[ \t]*(?:\r?\n|$)", re.M)
    return [(m.start(), m.end()) for m in pattern.finditer(text)]


_CHECKBOX = re.compile(r"^(?P<indent>[ \t]*)[-*+] \[(?P<status>.)\] ?(?P<text>.*)$")


@dataclass(frozen=True)
class ChecklistItem:
    line: str  # the full line, as written
    status: str  # the character in the brackets: ' ' open, 'x'/'X' done, others are plugin statuses
    text: str  # everything after the checkbox
    indent: str = ""

    @property
    def checked(self) -> bool:
        return self.status in "xX"


def parse_checklist(text: str) -> list[ChecklistItem | str]:
    """Each line of `text`: a ChecklistItem if it's a `- [ ]` item, else the raw line."""
    out: list[ChecklistItem | str] = []
    for line in text.splitlines():
        m = _CHECKBOX.match(line)
        out.append(ChecklistItem(line, m["status"], m["text"], m["indent"]) if m else line)
    return out
