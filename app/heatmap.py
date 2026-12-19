"""The habit heatmap: one cell per day, GitHub-style, for the TUI's activity panel.

Everything here is pure (no database, no UI). A day's cell describes **the tasks
dated that day** (`created_for`; skipped ones don't count):

- **brightness** is the share of them that are done, judged against that day's own
  task count (3 of 4 done is 75% bright whatever other days hold), not a global scale;
- **colour** is the score those tasks earned (points + streak bonuses), on a pink →
  cyan scale where cyan is the best day in view.

Days with no tasks are blank; days whose tasks are all undone show a dim `·`.
The layout (`calendar`, `month_labels`) follows hourglass's activity heatmap.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from app.data_models.habit import WEEKDAYS, Task, TaskStatus

PINK = (0xF4, 0x72, 0xB6)
CYAN = (0x22, 0xD3, 0xEE)
DARK = (0x16, 0x1B, 0x22)  # what a 0%-bright cell fades towards (the circadia theme's panel)
MIN_BRIGHTNESS = 0.3       # a day with one tick out of many still shows
LABEL_WIDTH = 4            # "Mon "
CELL_WIDTH = 2             # glyph + gap
CELL = "■"


@dataclass(frozen=True)
class Day:
    tasks: int   # tasks dated this day (not skipped)
    done: int
    score: int   # points + bonuses from the done ones

    @property
    def share(self) -> float:
        return self.done / self.tasks if self.tasks else 0.0


def daily(tasks: Iterable[Task]) -> dict[date, Day]:
    """Per-day counts from tasks, keyed by `created_for`."""
    acc: dict[date, list[int]] = {}
    for t in tasks:
        if t.status is TaskStatus.SKIPPED:
            continue
        n = acc.setdefault(t.created_for, [0, 0, 0])
        n[0] += 1
        if t.status is TaskStatus.DONE:
            n[1] += 1
            n[2] += t.points + t.bonus_awarded
    return {d: Day(*n) for d, n in acc.items()}


def mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = min(max(t, 0.0), 1.0)
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b, strict=True))  # type: ignore[return-value]


def hex_colour(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def cell_colour(day: Day, best: int) -> str:
    """Pink → cyan by score (relative to `best`), faded towards the background by the done share."""
    hue = mix(PINK, CYAN, day.score / best if best else 0.0)
    bright = MIN_BRIGHTNESS + (1 - MIN_BRIGHTNESS) * day.share
    return hex_colour(mix(DARK, hue, bright))


def cell(day: Day | None, best: int) -> str:
    if day is None or day.tasks == 0:
        return " "
    if day.done == 0:
        return "[dim]·[/dim]"
    return f"[{cell_colour(day, best)}]{CELL}[/]"


def calendar(end: date, weeks: int, week_starts_on: str = "mon") -> list[list[date | None]]:
    """7 rows (from `week_starts_on`) by `weeks` columns, ending with the week holding `end`;
    days after `end` are None."""
    offset = (end.weekday() - WEEKDAYS.index(week_starts_on)) % 7
    first = end - timedelta(days=offset) - timedelta(weeks=weeks - 1)
    return [[d if (d := first + timedelta(weeks=w, days=r)) <= end else None for w in range(weeks)]
            for r in range(7)]


def weeks_that_fit(width: int, most: int = 52) -> int:
    """Weeks of grid that fit a panel `width` characters wide inside (with room for a month name)."""
    return max(4, min(most, (width - LABEL_WIDTH - 2) // CELL_WIDTH))


def month_labels(grid: list[list[date | None]]) -> str:
    """The header: a month's name over the first week that starts in it."""
    line = [" "] * (LABEL_WIDTH + CELL_WIDTH * len(grid[0]) + 2)
    last_month, last_end = None, -1
    for week, start in enumerate(grid[0]):
        if start is None or start.month == last_month:
            continue
        col = LABEL_WIDTH + CELL_WIDTH * week
        name = start.strftime("%b")
        if col > last_end and col + len(name) <= len(line):
            line[col:col + len(name)] = name
            last_end = col + len(name)
        last_month = start.month
    return "".join(line).rstrip()


def heatmap_lines(days: dict[date, Day], end: date, weeks: int, week_starts_on: str = "mon",
                  today: date | None = None) -> list[str]:
    """The grid as Rich markup: the month header, then one line per weekday.
    `today` is underlined so you can find it."""
    grid = calendar(end, weeks, week_starts_on)
    shown = [d for row in grid for d in row if d is not None]
    best = max((days[d].score for d in shown if d in days), default=0)
    start = WEEKDAYS.index(week_starts_on)
    lines = [f"[dim]{month_labels(grid)}[/dim]"]
    for r, row in enumerate(grid):
        label = WEEKDAYS[(start + r) % 7].title() if r % 2 == 0 else ""
        cells = []
        for d in row:
            c = cell(days.get(d), best) if d is not None else " "
            if d is not None and d == today:
                c = f"[u]{c}[/u]" if c != " " else "[dim u]·[/]"
            cells.append(c)
        lines.append(f"[dim]{label:<{LABEL_WIDTH}}[/dim]" + " ".join(cells))
    return lines


def legend(best: int) -> str:
    """`done  · ■ ■ ■ all   score  ■■■■■ 0 → 12`: brightness steps, then the colour scale."""
    shades = " ".join(f"[{cell_colour(Day(4, n, best), best)}]{CELL}[/]" for n in (1, 2, 3, 4))
    ramp = "".join(f"[{hex_colour(mix(PINK, CYAN, i / 6))}]{CELL}[/]" for i in range(7))
    return (f"[dim]done[/dim] [dim]·[/dim] {shades} [dim]all[/dim]     "
            f"[dim]score[/dim] {ramp} [dim]0 → {best}[/dim]")


@dataclass(frozen=True)
class Summary:
    days: int           # days with tasks
    perfect: int        # days with every task done
    done: int
    tasks: int
    best_day: date | None
    best_score: int


def summarise(days: dict[date, Day], first: date, end: date) -> Summary:
    shown = {d: v for d, v in days.items() if first <= d <= end and v.tasks}
    best = max(shown, key=lambda d: (shown[d].score, d), default=None)
    return Summary(
        days=len(shown), perfect=sum(v.done == v.tasks for v in shown.values()),
        done=sum(v.done for v in shown.values()), tasks=sum(v.tasks for v in shown.values()),
        best_day=best, best_score=shown[best].score if best else 0,
    )
