"""circadia TUI — a live, keyboard-driven view of today's habits (Textual).

    circadia tui

Today's tasks sit at the top, then habits with a longer period (this week, this
month…) one row each, then every habit's streak and recent history, and the
score. `j`/`k` move the selection, `space` ticks the selected habit (for a weekly
habit, its oldest open task this week) and `u` unticks its latest tick. `t` lists
the templates (switch one on or off with `space`) and `?` shows every key.

The TUI is just another front-end, styled after hourglass's: every key press is
one call into the same app functions the CLI uses (`apply_completion`,
`undo_done`, `populate`, `collect`), which persists immediately, and the view
re-reads the database every few seconds, so `circadia done` or a populate run in
another shell shows up here too.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from rich.markup import escape
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.theme import BUILTIN_THEMES, Theme
from textual.widgets import Footer, OptionList, Static
from textual.widgets.option_list import Option

from app.cli import fmt_day, fmt_when, schedule_phrase
from app.collect import apply_completion, collect
from app import heatmap
from app.data_models.habit import HabitTemplate, Period, Task, TaskStatus, TemplateError, load_templates
from app.populate import populate
from app.schedule import instance_dates, next_due, period_kind, period_of
from app.scoring import HabitStats, Scorer
from app.settings import Settings
from app.storage import TaskRepository, TaskStateError
from app.storage.ledger import Run, RunRepository
from app.template_files import set_active

Clock = Callable[[], datetime]  # returns an aware datetime

TICK_SECONDS = 1.0   # clock redraw
SYNC_SECONDS = 3.0   # DB re-read cadence (picks up `circadia done` / populate from other shells)
NAME_WIDTH = 34      # task rows: name column (longer-period rows share it with their marks)
MARKS_WIDTH = 8      # longer-period rows: one mark per task this period
HABIT_WIDTH = 22     # habits panel: names are cut to this many characters
HISTORY = 10         # habits panel: how many recent periods the dots show
SCHEDULE_WIDTH = 38  # templates dialog: "week: mon, tue, wed, thu, fri at 00:30"
RUN_ROWS = 6         # runs panel: newest runs shown

# Two themes, picked by `ui.theme` in the config. Both define the same `cd-*`
# variables, which the CSS uses instead of `$panel-lighten-N` etc.: derived shades
# can't be computed from the terminal's ANSI colours. Same layout and palette roles
# as hourglass (hairline borders, one accent, state colours only where they mean
# something); the accent here is a dusk lavender, not sand. Both leave the background
# clear (`cd-bg` = the terminal's own background), so the view sits in your terminal's
# look as hourglass's `terminal` theme does; `background` stays a real colour only so
# Textual can derive muted text shades from it.
THEME = Theme(
    name="circadia",
    primary="#A9A1F0",     # lavender
    secondary="#7AA2F7",
    accent="#A9A1F0",
    foreground="#C9D1D9",
    background="#0E1116",
    surface="#0E1116",
    panel="#161B22",
    success="#8BD5A0",     # done
    warning="#E5C07B",     # streak bonus
    error="#F7768E",       # missed
    dark=True,
    # Without ansi=True, Textual runs every colour through an ANSI→truecolour filter that
    # turns `ansi_default` (the clear background) into a fixed colour. Hex colours are
    # unaffected; hourglass's terminal theme gets this from Textual's ansi-dark.
    ansi=True,
    variables={
        "border": "#A9A1F0",
        "border-blurred": "#30363D",
        "footer-background": "ansi_default",
        "footer-key-foreground": "#A9A1F0",
        "footer-key-background": "ansi_default",
        "footer-description-foreground": "#6E7681",
        "footer-item-background": "ansi_default",
        "block-cursor-background": "#A9A1F0",
        "block-cursor-foreground": "#0E1116",
        "cd-line": "#30363D",        # panel borders
        "ansi-background": "ansi_default",  # ansi=True themes must define these two
        "ansi-foreground": "ansi_default",
        "cd-bg": "ansi_default",     # the terminal's own background
        "cd-bar": "ansi_default",    # top bar background
        "cd-toast": "#161B22",
        "cd-on-accent": "#0E1116",   # text on the coloured badge
        "cd-select": "#1C2128",      # highlighted row in lists
        "cd-scrim": "ansi_default",  # behind dialogs
    },
)

# "terminal": the same roles on the terminal's own 16 ANSI colours (as lazygit does).
_ANSI = BUILTIN_THEMES["ansi-dark"]
TERMINAL_THEME = replace(
    _ANSI,
    name="circadia-terminal",
    primary="ansi_magenta",
    accent="ansi_magenta",
    secondary="ansi_blue",
    success="ansi_green",
    warning="ansi_yellow",
    error="ansi_red",
    variables={
        **_ANSI.variables,
        "border": "ansi_magenta",
        "border-blurred": "ansi_bright_black",
        "footer-background": "ansi_default",
        "footer-key-foreground": "ansi_magenta",
        "footer-key-background": "ansi_default",
        "footer-description-foreground": "ansi_bright_black",
        "footer-item-background": "ansi_default",
        "cd-line": "ansi_bright_black",
        "cd-bg": "ansi_default",
        "cd-bar": "ansi_default",
        "cd-toast": "ansi_default",
        "cd-on-accent": "ansi_black",
        "cd-select": "ansi_default",
        "cd-scrim": "ansi_default",
    },
)

THEMES = {"circadia": THEME, "terminal": TERMINAL_THEME}  # config value -> Textual theme

SEP = "  [dim]·[/dim]  "


def key(k: str) -> str:
    """A key hint, lazygit-style: the key in the accent colour."""
    return f"[b $primary]{k}[/]"


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def cut(text: str, width: int) -> str:
    """`text` cut to `width` visible characters (with …) and padded to exactly that width."""
    raw = text if len(text) <= width else text[: width - 1] + "…"
    return escape(raw) + " " * (width - len(raw))


# --------------------------------------------------------------------------- #
# the snapshot: everything the view shows, read in one go
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Row:
    """One selectable line: a habit's tasks in its current period (one task for a daily habit)."""

    template_id: str
    period_key: str
    tasks: tuple[Task, ...]  # every task this period, skipped ones too, by instance
    expected: int            # tasks the period will have (from the template; else what exists)

    @property
    def key(self) -> str:
        return f"{self.template_id}/{self.period_key}"

    @property
    def label(self) -> str:
        return self.tasks[-1].label

    @property
    def done(self) -> int:
        return sum(t.status is TaskStatus.DONE for t in self.tasks)

    @property
    def needed(self) -> int:
        """Tasks that count this period: expected ones that weren't skipped."""
        return self.expected - sum(t.status is TaskStatus.SKIPPED for t in self.tasks)

    @property
    def complete(self) -> bool:
        return self.done >= self.needed

    @property
    def earned(self) -> int:
        return sum(t.points + t.bonus_awarded for t in self.tasks if t.status is TaskStatus.DONE)

    def next_open(self, now: datetime) -> Task | None:
        """What `space` ticks: the oldest open task that hasn't expired."""
        return next((t for t in self.tasks if t.status is TaskStatus.OPEN and t.expires_at > now), None)

    def last_done(self) -> Task | None:
        """What `u` unticks: the most recent completion."""
        done = [t for t in self.tasks if t.status is TaskStatus.DONE and t.completed_at is not None]
        return max(done, key=lambda t: t.completed_at) if done else None


@dataclass(frozen=True)
class Habit:
    stats: HabitStats
    history: tuple[str, ...]  # statuses of the last HISTORY periods, oldest first


@dataclass(frozen=True)
class Snapshot:
    now: datetime
    day: date
    daily: tuple[Row, ...]        # today, from daily habits
    longer: tuple[Row, ...]       # this week's (month's…) habits that still have live tasks
    habits: tuple[Habit, ...]
    score: int
    week: int                     # earned since the week started
    month: int                    # earned since the month started
    streaks: dict[str, int]       # template id -> current streak
    runs: tuple[Run, ...]
    days: dict[date, heatmap.Day]  # per-day counts for the activity heatmap

    @property
    def rows(self) -> tuple[Row, ...]:
        """Every selectable row, in screen order."""
        return self.daily + self.longer


def read_snapshot(conn: sqlite3.Connection, now: datetime, tz: ZoneInfo, *, week_starts_on: str = "mon",
                  templates: Mapping[str, HabitTemplate] | None = None) -> Snapshot:
    """Read everything the main screen shows: the same queries as `circadia today` and `score`.

    `templates` (by id) only tells a longer-period row how many tasks its period
    will have, so tasks still to come show as `·`.
    """
    now = now.astimezone(UTC)
    day = now.astimezone(tz).date()
    repo = TaskRepository(conn)
    groups: dict[tuple[str, str], list[Task]] = defaultdict(list)
    for t in repo.live(now):
        groups[(t.template_id, t.period_key)].append(t)
    daily, longer = [], []
    for (template_id, period_key), live in groups.items():
        tasks = repo.list(template_id=template_id, period_key=period_key)
        kind = period_kind(period_key)
        expected = len(tasks)
        template = (templates or {}).get(template_id)
        if template is not None and kind is not None and kind is template.schedule.period:
            span = period_of(kind, live[0].created_for, week_starts_on)
            expected = max(expected, len(instance_dates(template, span, week_starts_on)))
        row = Row(template_id, period_key, tuple(sorted(tasks, key=lambda t: t.instance)), expected)
        (daily if kind in (Period.DAY, None) else longer).append(row)
    by_name = lambda r: (r.label.lower(), r.period_key)  # noqa: E731

    scorer = Scorer(conn, tz)
    total = scorer.score(now).total

    def earned_since(d: date) -> int:
        start = datetime.combine(d, datetime.min.time(), tzinfo=tz) - timedelta(microseconds=1)
        return total - scorer.score(start).total

    habits = tuple(Habit(s, tuple(p.status for p in scorer.periods(s.template_id, now)[-HISTORY:]))
                   for s in scorer.habits(now))
    return Snapshot(
        now=now, day=day, daily=tuple(sorted(daily, key=by_name)), longer=tuple(sorted(longer, key=by_name)),
        habits=habits, score=total,
        week=earned_since(period_of(Period.WEEK, day, week_starts_on).start),
        month=earned_since(day.replace(day=1)),
        streaks={h.stats.template_id: h.stats.current_streak for h in habits},
        runs=tuple(RunRepository(conn).recent(RUN_ROWS)),
        days=heatmap.daily(repo.list()),
    )


# --------------------------------------------------------------------------- #
# panel text (pure: Snapshot in, markup out)
# --------------------------------------------------------------------------- #

MARKS = {
    TaskStatus.DONE: "[$success]✓[/]",
    TaskStatus.MISSED: "[$error]✗[/]",
    TaskStatus.SKIPPED: "[dim]–[/dim]",
    TaskStatus.OPEN: "[dim]○[/dim]",
}


def row_glyph(row: Row) -> str:
    """Single-width state glyphs: ✓ complete, ◐ part done, ○ not started."""
    if row.complete:
        return MARKS[TaskStatus.DONE]
    return "[b $primary]◐[/]" if row.done else MARKS[TaskStatus.OPEN]


def marks_text(row: Row) -> str:
    """One mark per task this period: ✓ done, ○ open, – skipped, · not created yet."""
    marks = [MARKS[t.status] for t in row.tasks] + ["[dim]·[/dim]"] * (row.expected - len(row.tasks))
    return "".join(marks) + " " * max(0, MARKS_WIDTH - len(marks))


def points_text(row: Row) -> str:
    """Points earned this period (`+1`, `+2 +3` with a streak bonus), or what's on offer, dim."""
    bonus = sum(t.bonus_awarded for t in row.tasks if t.status is TaskStatus.DONE)
    if not row.done:
        return f"[dim]{'+' + str(row.tasks[-1].points):>3}[/dim]"
    pts = f"+{row.earned - bonus}"
    return f"[$success]{pts:>3}[/]" + (f" [b $warning]+{bonus}[/]" if bonus else "")


def row_text(row: Row, tz: ZoneInfo, *, selected: bool = False, longer: bool = False) -> str:
    """`▌ ✓ Meditate (20 min)             +1  09:12 obsidian`, or for a longer period
    `▌ ◐ Practice guitar       ✓○·       +1  1/3 · Mon 11:00 cli`."""
    cursor = "[b $primary]▌[/]" if selected else " "
    name = cut(row.label, NAME_WIDTH - MARKS_WIDTH - 1 if longer else NAME_WIDTH)
    if selected:
        name = f"[b]{name}[/b]"
    elif row.complete:
        name = f"[dim]{name}[/dim]"
    if longer:
        name += " " + marks_text(row)
    last = row.last_done()
    notes = [f"{row.done}/{row.needed}"] if longer else []
    if last is not None:
        local = last.completed_at.astimezone(tz)
        notes.append(f"{local:%a %H:%M}" if longer else f"{local:%H:%M}")
        notes[-1] += f" {last.completed_via or ''}".rstrip()
    note = f"[dim]{escape(' · '.join(notes))}[/dim]" if notes else ""
    return f"{cursor} {row_glyph(row)} {name} {points_text(row)}  {note}".rstrip()


def rows_text(rows: tuple[Row, ...], selected: str | None, tz: ZoneInfo, *, longer: bool = False) -> str:
    return "\n".join(row_text(r, tz, selected=r.key == selected, longer=longer) for r in rows)


def complete_count(rows: tuple[Row, ...]) -> int:
    return sum(r.complete for r in rows)


def today_subtitle(snap: Snapshot) -> str:
    if not snap.daily:
        return ""
    return f"{complete_count(snap.daily)}/{len(snap.daily)} done · +{sum(r.earned for r in snap.daily)}"


def longer_title(snap: Snapshot) -> str:
    kinds = {period_kind(r.period_key) for r in snap.longer}
    return f"this {next(iter(kinds)).value}" if len(kinds) == 1 else "longer periods"


def empty_today_text() -> str:
    return f"[dim]No tasks yet — press[/dim] {key('p')} [dim]to populate;[/dim] {key('t')} [dim]lists the templates[/dim]"


def history_dots(history: tuple[str, ...], width: int = HISTORY) -> str:
    """Recent periods, oldest first: ● done, ○ missed (red), ◐ open, · skipped."""
    marks = {"done": "[$success]●[/]", "missed": "[$error]○[/]", "open": "[b $primary]◐[/]",
             "skipped": "[dim]·[/dim]"}
    return " " * (width - len(history)) + "".join(marks.get(s, "?") for s in history)


def habit_row(h: Habit) -> str:
    s = h.stats
    rate = "—" if s.completion_rate is None else f"{s.completion_rate:.0%}"
    streak = f"[b $primary]{s.current_streak:>6}[/]" if s.current_streak else f"[dim]{0:>6}[/dim]"
    best = f"{s.best_streak:>4}" if s.best_streak else f"[dim]{0:>4}[/dim]"
    return f"{cut(s.name, HABIT_WIDTH)}  {history_dots(h.history)}  {streak}  {best}  [dim]{rate:>5}[/dim]"


def habits_text(snap: Snapshot) -> str:
    score = (f"[dim]score[/dim] [b $primary]{snap.score}[/]{SEP}[dim]this week[/dim] +{snap.week}"
             f"{SEP}[dim]this month[/dim] +{snap.month}")
    if not snap.habits:
        return score + "\n[dim]no history yet[/dim]"
    header = f"[dim]{'':{HABIT_WIDTH}}  {'recent':>{HISTORY}}  {'streak':>6}  {'best':>4}  {'done':>5}[/dim]"
    return "\n".join([score, "", header, *(habit_row(h) for h in snap.habits)])


def activity_text(snap: Snapshot, weeks: int, week_starts_on: str = "mon") -> str:
    """The activity panel: the heatmap (see app/heatmap.py), its legend and a summary line."""
    grid = heatmap.calendar(snap.day, weeks, week_starts_on)
    first = next(d for d in grid[0] if d is not None)
    lines = heatmap.heatmap_lines(snap.days, snap.day, weeks, week_starts_on, today=snap.day)
    s = heatmap.summarise(snap.days, first, snap.day)
    lines += ["", heatmap.legend(s.best_score)]
    if s.days:
        rate = f"{s.done / s.tasks:.0%}" if s.tasks else "—"
        best = f"{SEP}[dim]best[/dim] {fmt_day(s.best_day)} (+{s.best_score})" if s.best_score else ""
        lines.append(f"[b $primary]{s.done}[/][dim]/{s.tasks} done ({rate}){SEP}"
                     f"{plural(s.perfect, 'perfect day')} of {s.days}[/dim]{best}")
    return "\n".join(lines)


def run_row(run: Run, tz: ZoneInfo) -> str:
    if run.kind == "populate":
        what = f"created {run.created}{SEP}sent {run.sent}{SEP}missed {run.missed}"
    else:
        what = f"collected {run.collected}"
    line = f"[dim]{fmt_when(run.started_at, tz):<16}[/dim] {run.kind:<8}  {what}"
    if run.errors:
        line += f"  [$error]{plural(len(run.errors), 'problem')}[/]"
    return line


def runs_text(snap: Snapshot, tz: ZoneInfo) -> str:
    return "\n".join(run_row(r, tz) for r in snap.runs) if snap.runs else "[dim]no runs yet[/dim]"


def status_line(snap: Snapshot) -> str:
    """The top bar's middle: how today is going."""
    if not snap.rows:
        return "no tasks today"
    bits = [f"{complete_count(snap.daily)} of {len(snap.daily)} done today"] if snap.daily else []
    if open_longer := len(snap.longer) - complete_count(snap.longer):
        bits.append(f"{open_longer} to go {longer_title(snap)}")
    return " · ".join(bits)


# --------------------------------------------------------------------------- #
# templates: the list, with switching each one on and off
# --------------------------------------------------------------------------- #

class TemplatesScreen(ModalScreen[None]):
    """The habit templates: schedule, next due time, current streak, on or off.

    `space` switches the highlighted template on or off by rewriting `active` in its
    JSON file (`app.template_files.set_active`, as `circadia templates enable/disable`).
    The next populate follows; tasks that already exist are left alone.
    """

    BINDINGS = [Binding("escape", "close", "close"), Binding("t", "close", show=False),
                Binding("q", "close", show=False),
                Binding("space", "toggle_active", "on/off"), Binding("enter", "toggle_active", show=False)]

    def __init__(self, templates: Sequence[HabitTemplate], errors: list[str], streaks: dict[str, int],
                 next_times: dict[str, datetime | None], tz: ZoneInfo, folder: str) -> None:
        super().__init__()
        self.templates = list(templates)
        self.errors = errors
        self.streaks = streaks
        self.next_times = next_times
        self.tz = tz
        self.folder = folder

    def compose(self) -> ComposeResult:
        with Vertical(id="picker") as box:
            box.border_title = "templates"
            box.border_subtitle = f"{key('space')} [dim]on/off[/dim]  {key('esc')} [dim]close[/dim]"
            yield Static(f"[dim]{escape(self.folder)}[/dim]", id="folder")
            yield Static(f"[dim]{'':5}  {'habit':20}  {'schedule':{SCHEDULE_WIDTH}}  {'next due':16}  streak[/dim]",
                         id="template-header")
            if self.templates:
                yield OptionList(*(Option(self._row(t), id=t.id) for t in self.templates), id="template-list")
            else:
                yield Static("[dim]no templates yet — add a JSON file to the folder above[/dim]",
                             id="no-templates")
            if self.errors:
                yield Static("\n".join(f"[$error]![/] {escape(e)}" for e in self.errors), id="template-errors")

    def _row(self, t: HabitTemplate) -> str:
        streak = self.streaks.get(t.id, 0)
        state = "[$success]●[/] [dim]on [/dim]" if t.active else "[dim]○ off[/dim]"
        name = cut(t.name, 20) if t.active else f"[dim]{cut(t.name, 20)}[/dim]"
        nxt = self.next_times.get(t.id) if t.active else None
        when = fmt_when(nxt, self.tz) if nxt else "—"
        return "  ".join([state, name, f"[dim]{cut(schedule_phrase(t), SCHEDULE_WIDTH)}[/dim]",
                          f"{when:<16}",
                          f"[b $primary]{streak:>2}[/]" if streak else f"[dim]{0:>2}[/dim]"])

    def action_toggle_active(self) -> None:
        if not self.templates:
            return
        options = self.query_one("#template-list", OptionList)
        i = options.highlighted
        if i is None:
            return
        template = self.templates[i]
        try:
            saved = set_active(template, not template.active)
        except TemplateError as exc:
            self.app.notify(escape(str(exc)), severity="error", timeout=10)
            return
        self.templates[i] = saved
        options.replace_option_prompt_at_index(i, self._row(saved))
        if saved.active:
            self.app.notify(f"{escape(saved.name)} is on: the next populate creates its tasks")
        else:
            self.app.notify(f"{escape(saved.name)} is off: the next populate stops creating its tasks "
                            "(open ones stay)")

    def action_close(self) -> None:
        self.dismiss(None)


# --------------------------------------------------------------------------- #
# help
# --------------------------------------------------------------------------- #

HELP_KEYS = [
    ("j k  ↓ ↑", "move the selection"),
    ("space  x", "tick the selected habit; on one that's finished, untick it"),
    ("u", "untick the selected habit's latest tick"),
    ("p", "populate: collect, create due tasks, mark missed, write the note"),
    ("c", "collect now: read ticks back from the note"),
    ("t", "templates: see them, space switches one on or off"),
    ("a  h  r", "show / hide the activity, habits and runs panels"),
    ("?", "this help"),
    ("q", "quit (nothing keeps running)"),
]

HELP_MARKS = [
    ("[$success]✓[/]  [dim]○[/dim]  [b $primary]◐[/]", "done · open · part done (a weekly habit)"),
    ("[dim]–  ·[/dim]", "skipped · still to come this period"),
    ("[$success]●[/]  [$error]○[/]  [b $primary]◐[/]", "history: done · missed · in progress"),
    ("[$success]+1[/] [b $warning]+3[/]", "points earned · a streak bonus"),
    ("[#F472B6]■[/][#8BA2D2]■[/][#22D3EE]■[/]", "activity: colour = that day's score, pink → cyan (the best day)"),
    ("[#6B4A6F]■[/] [#F472B6]■[/]", "activity: brightness = share of that day's tasks done"),
]


def help_text() -> str:
    keys = "\n".join(f"{key(k):<{12 + len(key(''))}} [dim]{escape(what)}[/dim]" for k, what in HELP_KEYS)
    marks = "\n".join(f"{m}   [dim]{what}[/dim]" for m, what in HELP_MARKS)
    note = ("[dim]Ticks here score exactly like ticks in Obsidian; the next populate shows them in the "
            "note. The view re-reads the database every few seconds, so the CLI's changes appear too.[/dim]")
    return f"[b]keys[/b]\n{keys}\n\n[b]marks[/b]\n{marks}\n\n{note}"


class HelpScreen(ModalScreen[None]):
    BINDINGS = [Binding("escape", "close", "close"), Binding("question_mark", "close", show=False),
                Binding("q", "close", show=False)]

    def compose(self) -> ComposeResult:
        with Vertical(id="help") as box:
            box.border_title = "help"
            box.border_subtitle = f"{key('esc')} [dim]close[/dim]"
            yield Static(help_text(), id="help-text")

    def action_close(self) -> None:
        self.dismiss(None)


# --------------------------------------------------------------------------- #
# main app
# --------------------------------------------------------------------------- #

class CircadiaApp(App[None]):
    TITLE = "circadia"
    ENABLE_COMMAND_PALETTE = False  # the footer needs the room

    CSS = """
    Screen { align: center top; background: $cd-bg; }

    /* top bar: badge left, clock right (as in hourglass) */
    #topbar { dock: top; height: 1; background: $cd-bar; }
    #brand { width: auto; padding: 0 1; background: $primary; color: $cd-on-accent; text-style: bold; }
    #topstate { width: 1fr; padding: 0 1; color: $text-muted; }
    #clock { width: auto; padding: 0 1; color: $text-muted; }
    #topbar.complete #brand { background: $success; }

    #main { width: 80; max-width: 100%; height: auto; margin-top: 1; }

    /* panels: rounded hairline borders with the title set into the border */
    .panel {
        width: 100%; height: auto; padding: 0 1;
        border: round $cd-line;
        border-title-color: $text-muted; border-title-style: bold;
        border-subtitle-color: $text-muted;
        text-wrap: nowrap; text-overflow: clip;
    }
    #today { border: round $primary; border-title-color: $primary; border-subtitle-color: $primary; }
    .complete #today { border: round $success; border-title-color: $success; border-subtitle-color: $success; }

    Footer { background: $cd-bg; }

    Toast { background: $cd-toast; border-left: outer $primary; }
    Toast.-error { border-left: outer $error; }
    Toast.-warning { border-left: outer $warning; }

    TemplatesScreen, HelpScreen { align: center middle; background: $cd-scrim; }
    #help {
        width: 86; max-width: 100%; height: auto; max-height: 90%; padding: 1 2;
        border: round $primary; background: $cd-bg;
        border-title-color: $primary; border-title-style: bold;
        border-subtitle-color: $text-muted;
    }
    #picker {
        width: 100; max-width: 100%; height: auto; max-height: 80%; padding: 0 1 1 1;
        border: round $primary; background: $cd-bg;
        border-title-color: $primary; border-title-style: bold;
        border-subtitle-color: $text-muted;
    }
    #folder { margin: 1 1; }
    #template-header { padding: 0 1; text-wrap: nowrap; text-overflow: clip; }
    #template-list { height: auto; max-height: 20; border: none; background: $cd-bg; }
    #template-list > .option-list--option-highlighted {
        background: $cd-select; color: $foreground; text-style: none;
    }
    #template-list:focus > .option-list--option-highlighted { background: $cd-line; }
    #no-templates, #template-errors { padding: 1 1 0 1; }
    """

    BINDINGS = [
        Binding("j", "move(1)", "select", key_display="j/k"),
        Binding("down", "move(1)", "select", show=False),
        Binding("k", "move(-1)", "select", show=False),
        Binding("up", "move(-1)", "select", show=False),
        Binding("space", "tick", "tick"),
        Binding("x", "tick", "tick", show=False),
        Binding("u", "untick", "undo"),
        Binding("p", "populate", "populate"),
        Binding("c", "collect", "collect"),
        Binding("t", "templates", "templates"),
        Binding("h", "toggle_panel('habits')", "habits", show=False),  # kept out of the footer for width
        Binding("r", "toggle_panel('runs')", "runs", show=False),
        Binding("a", "toggle_panel('activity')", "activity", show=False),
        Binding("question_mark", "help", "help", key_display="?"),
        Binding("q", "quit", "quit"),
    ]

    def __init__(self, settings: Settings, conn: sqlite3.Connection, tz: ZoneInfo,
                 *, clock: Clock | None = None) -> None:
        super().__init__()
        for theme in THEMES.values():
            self.register_theme(theme)
        self.theme = THEMES[settings.ui.theme].name
        self.settings = settings
        self.conn = conn
        self.tz = tz
        self.clock: Clock = clock or (lambda: datetime.now(UTC))
        self.snap: Snapshot | None = None
        self.selected: str | None = None  # Row.key; kept across re-reads so the cursor doesn't jump

    def compose(self) -> ComposeResult:
        with Horizontal(id="topbar"):
            yield Static("circadia", id="brand")
            yield Static("", id="topstate")
            yield Static("", id="clock")
        with Vertical(id="main"):
            for name in ("today", "longer", "activity", "habits", "runs"):
                panel = Static("", id=name, classes="panel")
                panel.border_title = name
                yield panel
        yield Footer()

    def on_mount(self) -> None:
        # Grab the main screen's widgets once: `query_one` searches the *active* screen,
        # so querying from the interval while a dialog is open would raise NoMatches.
        self._topbar = self.query_one("#topbar", Horizontal)
        self._main = self.query_one("#main", Vertical)
        self._topstate = self.query_one("#topstate", Static)
        self._clock = self.query_one("#clock", Static)
        self._today = self.query_one("#today", Static)
        self._longer = self.query_one("#longer", Static)
        self._habits = self.query_one("#habits", Static)
        self._runs = self.query_one("#runs", Static)
        self._activity = self.query_one("#activity", Static)
        self._runs.display = False  # `r` shows it
        self._runs.border_subtitle = "populate / collect"
        self.sync()
        self.set_interval(TICK_SECONDS, self.tick)
        self.set_interval(SYNC_SECONDS, self.sync)

    # ------------------------------------------------------------- view

    def _templates(self) -> dict[str, HabitTemplate]:
        folder = self.settings.circadia.templates_dir
        return {t.id: t for t in load_templates(folder).templates} if folder.is_dir() else {}

    def sync(self) -> None:
        """Re-read everything from the database and redraw. The selection survives the re-read;
        if it has gone, it moves to the first row that's still to do."""
        self.snap = read_snapshot(self.conn, self.clock(), self.tz, templates=self._templates(),
                                  week_starts_on=self.settings.circadia.week_starts_on)
        keys = [r.key for r in self.snap.rows]
        if self.selected not in keys:
            todo = next((r.key for r in self.snap.rows if not r.complete), None)
            self.selected = todo if todo is not None else (keys[0] if keys else None)
        self.refresh_view()

    def tick(self) -> None:
        now = self.clock().astimezone(self.tz)
        self._clock.update(f"{now:%a %d %b}  [b]{now:%H:%M}[/b]")
        if self.snap is not None and now.date() != self.snap.day:
            self.sync()  # past midnight: a new day's tasks

    def refresh_view(self) -> None:
        snap = self.snap
        if snap is None:
            return
        self._today.border_title = f"today · {fmt_day(snap.day)}"
        self._today.border_subtitle = today_subtitle(snap)
        self._today.update(rows_text(snap.daily, self.selected, self.tz) if snap.daily else empty_today_text())

        self._longer.display = bool(snap.longer)
        if snap.longer:
            self._longer.border_title = longer_title(snap)
            self._longer.border_subtitle = (f"{complete_count(snap.longer)}/{len(snap.longer)} done"
                                            f" · +{sum(r.earned for r in snap.longer)}")
            self._longer.update(rows_text(snap.longer, self.selected, self.tz, longer=True))

        self._habits.border_subtitle = f"last {HISTORY} periods" if snap.habits else ""
        self._habits.update(habits_text(snap))
        self._runs.update(runs_text(snap, self.tz))
        if self._activity.display:
            inner = (self._main.size.width or 80) - 4  # the panel's border and padding
            weeks = heatmap.weeks_that_fit(inner)
            self._activity.border_subtitle = f"last {weeks} weeks"
            self._activity.update(activity_text(snap, weeks, self.settings.circadia.week_starts_on))

        self._topstate.update(status_line(snap))
        complete = bool(snap.daily) and complete_count(snap.daily) == len(snap.daily)
        for node in (self._main, self._topbar):
            node.set_class(complete, "complete")
        self.tick()
        self.refresh_bindings()

    @property
    def row(self) -> Row | None:
        """The selected row."""
        return next((r for r in self.snap.rows if r.key == self.selected), None) if self.snap else None

    # ---------------------------------------------------------- actions

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """Hide keys that can't do anything right now (the footer drops them)."""
        rows = self.snap.rows if self.snap else ()
        if action == "move":
            return len(rows) > 1
        if action == "tick":
            return bool(rows)
        if action == "untick":
            return self.row is not None and self.row.done > 0
        return True

    def action_move(self, step: int) -> None:
        keys = [r.key for r in self.snap.rows] if self.snap else []
        if not keys:
            return
        i = keys.index(self.selected) if self.selected in keys else 0
        self.selected = keys[max(0, min(len(keys) - 1, i + step))]
        self.refresh_view()

    def action_tick(self) -> None:
        """Tick the selected habit's oldest open task: the same path as `circadia done`.
        On a habit that's already complete, `space` unticks instead (as a toggle would)."""
        row = self.row
        if row is None:
            return
        now = self.clock().astimezone(UTC)
        task = row.next_open(now)
        if task is None:
            if row.done:
                self.action_untick()
            else:
                self.notify(f"nothing left to tick for {escape(row.label)}", severity="warning")
            return
        outcome = apply_completion(TaskRepository(self.conn), task, now, via="tui",
                                   bonus_for=Scorer(self.conn, self.tz).bonus_for_completion)
        if outcome.task is None:
            self.notify(escape(outcome.notice or "nothing changed"), severity="warning")
        else:
            bonus = outcome.task.bonus_awarded
            extra = f"  [b $warning]+{bonus} streak bonus[/]" if bonus else ""
            self.notify(f"[$success]✓[/] {escape(task.label)}  +{task.points}{extra}")
        self.sync()

    def action_untick(self) -> None:
        """Undo the selected habit's latest tick (as `circadia undo` does)."""
        row = self.row
        task = row.last_done() if row else None
        if task is None:
            return
        try:
            undone = TaskRepository(self.conn).undo_done(task.id, self.clock().astimezone(UTC))
        except (KeyError, TaskStateError) as exc:
            self.notify(escape(str(exc)), severity="error")
        else:
            msg = f"{escape(task.label)} is {undone.status.value} again"
            if task.sink and task.completed_via == task.sink:
                self.notify(f"{msg} — untick it in {task.sink} too, or the next collect ticks it again",
                            severity="warning", timeout=8)
            else:
                self.notify(msg)
        self.sync()

    def action_populate(self) -> None:
        """Run populate now: collect ticks, create due tasks, mark expired ones missed, write the note."""
        report = populate(self.settings, self.conn, now=self.clock(), tz=self.tz)
        c = report.collected
        msg = f"populate: created {len(report.created)} · missed {len(report.missed)} · sent {sum(report.sent.values())}"
        if c is not None and c.done:
            msg += f" · collected {len(c.done)}"
        self._report(msg, report.errors + (c.errors if c else ()), c.notices if c else ())

    def action_collect(self) -> None:
        """Read ticks back from the sinks (e.g. the Obsidian note) and mark those tasks done."""
        report = collect(self.settings, self.conn, now=self.clock(), tz=self.tz)
        self._report(f"collect: {plural(len(report.done), 'task')} ticked", report.errors, report.notices)

    def _report(self, msg: str, errors: tuple[str, ...], notices: tuple[str, ...] = ()) -> None:
        self.notify(msg)
        for n in notices:
            self.notify(escape(n), severity="warning", timeout=8)
        for e in errors:
            self.notify(escape(e), severity="error", timeout=10)
        self.sync()

    def action_toggle_panel(self, name: str) -> None:
        panel = {"habits": self._habits, "runs": self._runs, "activity": self._activity}[name]
        panel.display = not panel.display
        self.refresh_view()

    def action_help(self) -> None:
        self.push_screen(HelpScreen())

    def action_templates(self) -> None:
        folder = self.settings.circadia.templates_dir
        if not folder.is_dir():
            self.notify(f"templates folder {escape(str(folder))} doesn't exist yet", severity="warning")
            return
        result = load_templates(folder)
        now = self.clock()
        wso = self.settings.circadia.week_starts_on
        next_times = {t.id: next_due(t, now, week_starts_on=wso, tz=self.tz) for t in result.templates}
        self.push_screen(TemplatesScreen(result.templates, [str(e) for e in result.errors],
                                         self.snap.streaks if self.snap else {}, next_times, self.tz, str(folder)),
                         lambda _: self.sync())


def run(settings: Settings, conn: sqlite3.Connection, tz: ZoneInfo) -> None:
    CircadiaApp(settings, conn, tz).run()
