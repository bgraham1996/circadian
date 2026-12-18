"""Scoring and streaks. Every number comes from values stored on the tasks (points,
scoring rules and bonuses are snapshotted), so editing a template never changes
past scores.

**Streaks count periods, not tasks.** A habit's tasks are grouped by period
(`period_key`: a day, a week, a quarter, …). As of a given time, a period is:

- `done`    every task in it is done (skipped tasks don't count against it)
- `missed`  any task in it is missed — this resets the streak to 0
- `open`    still in progress: no task missed, at least one not done yet.
            The latest open period doesn't break the streak.
- `skipped` every task in it was skipped; passed over without breaking anything

The **current streak** is the run of `done` periods ending at the latest one
(ignoring a trailing open period). Periods with no tasks at all (a paused or
brand-new habit) are simply absent and don't break a streak.

**Streak bonus:** when completing a task finishes its period and that makes the
streak a multiple of the task's snapshotted `streak_length`, the task earns its
`streak_bonus`. collect stores it on the task (`bonus_awarded`).

**Score** = points of done tasks + their bonuses + score entries ("used"
entries are negative).

Status "as of" a time: a task counts as done if completed by then, missed if it
had expired by then without being done, and open otherwise; tasks dated after
that day are ignored. So every number can be asked about the past.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from app.data_models.habit import Task, TaskStatus
from app.schedule import local_zone
from app.storage import ScoreRepository, TaskRepository


@dataclass(frozen=True)
class PeriodResult:
    period_key: str
    first_day: date  # earliest created_for among its tasks
    status: str  # done | missed | open | skipped
    tasks: tuple[Task, ...]


@dataclass(frozen=True)
class ScoreBreakdown:
    points: int  # from done tasks
    bonus: int  # streak bonuses on done tasks
    entries: int  # score entries (used entries are negative)

    @property
    def total(self) -> int:
        return self.points + self.bonus + self.entries


@dataclass(frozen=True)
class HabitStats:
    template_id: str
    name: str  # the latest task's name
    current_streak: int
    best_streak: int
    completion_rate: float | None  # done / (done + missed), None if nothing has finished yet
    done: int
    missed: int


# --------------------------------------------------------------------------- #
# Pure functions
# --------------------------------------------------------------------------- #


def status_at(task: Task, at: datetime) -> TaskStatus:
    """What the task's status was (or is) at `at`."""
    if task.status is TaskStatus.SKIPPED:
        return TaskStatus.SKIPPED
    if task.status is TaskStatus.DONE and task.completed_at is not None and task.completed_at <= at:
        return TaskStatus.DONE
    if task.expires_at <= at:
        return TaskStatus.MISSED
    return TaskStatus.OPEN


def periods(tasks: Iterable[Task], as_of: datetime, tz: ZoneInfo) -> list[PeriodResult]:
    """One template's tasks grouped into periods, oldest first, with each period's status as of `as_of`."""
    last_day = as_of.astimezone(tz).date()
    groups: dict[str, list[Task]] = defaultdict(list)
    for t in tasks:
        if t.created_for <= last_day:
            groups[t.period_key].append(t)
    out = []
    for key, group in groups.items():
        statuses = [status_at(t, as_of) for t in group]
        if TaskStatus.MISSED in statuses:
            status = "missed"
        elif all(s is TaskStatus.SKIPPED for s in statuses):
            status = "skipped"
        elif all(s in (TaskStatus.DONE, TaskStatus.SKIPPED) for s in statuses):
            status = "done"
        else:
            status = "open"
        out.append(PeriodResult(key, min(t.created_for for t in group), status, tuple(group)))
    out.sort(key=lambda p: (p.first_day, p.period_key))
    return out


def current_streak(results: Sequence[PeriodResult]) -> int:
    rest = [p for p in results if p.status != "skipped"]
    if rest and rest[-1].status == "open":
        rest = rest[:-1]
    n = 0
    for p in reversed(rest):
        if p.status != "done":
            break
        n += 1
    return n


def best_streak(results: Sequence[PeriodResult]) -> int:
    best = run = 0
    for p in results:
        if p.status == "done":
            run += 1
            best = max(best, run)
        elif p.status == "missed":
            run = 0
    return best


# --------------------------------------------------------------------------- #
# Against the database
# --------------------------------------------------------------------------- #


class Scorer:
    def __init__(self, conn: sqlite3.Connection, tz: ZoneInfo | None = None) -> None:
        self.tasks = TaskRepository(conn)
        self.entries = ScoreRepository(conn)
        self.tz = tz or local_zone()

    def periods(self, template_id: str, as_of: datetime | None = None) -> list[PeriodResult]:
        return periods(self.tasks.list(template_id=template_id), _at(as_of), self.tz)

    def streak(self, template_id: str, as_of: datetime | None = None) -> int:
        return current_streak(self.periods(template_id, as_of))

    def best_streak(self, template_id: str, as_of: datetime | None = None) -> int:
        return best_streak(self.periods(template_id, as_of))

    def bonus_for_completion(self, task: Task, completed_at: datetime) -> int:
        """The bonus `task` earns if it's completed at `completed_at` (not yet stored as done).

        Only the completion that finishes its period can earn it, judged at the
        moment the period became complete.
        """
        rules = task.scoring
        if rules.streak_length <= 0 or rules.streak_bonus <= 0:
            return 0
        done_now = replace(task, status=TaskStatus.DONE, completed_at=completed_at)
        siblings = [done_now if t.id == task.id else t for t in self.tasks.list(template_id=task.template_id)]
        in_period = [t for t in siblings if t.period_key == task.period_key]
        if not all(t.status in (TaskStatus.DONE, TaskStatus.SKIPPED) for t in in_period):
            return 0
        finished_at = max(t.completed_at for t in in_period if t.status is TaskStatus.DONE)
        results = periods(siblings, finished_at, self.tz)
        upto = []
        for p in results:
            upto.append(p)
            if p.period_key == task.period_key:
                break
        if not upto or upto[-1].period_key != task.period_key or upto[-1].status != "done":
            return 0
        n = current_streak(upto)
        return rules.streak_bonus if n > 0 and n % rules.streak_length == 0 else 0

    def score(self, as_of: datetime | None = None) -> ScoreBreakdown:
        at = _at(as_of)
        done = [t for t in self.tasks.list(status=TaskStatus.DONE) if t.completed_at and t.completed_at <= at]
        entries = sum(e.points for e in self.entries.list() if e.at <= at)
        return ScoreBreakdown(sum(t.points for t in done), sum(t.bonus_awarded for t in done), entries)

    def completion_rate(self, template_id: str, since: date | None = None, until: date | None = None) -> float | None:
        """done / (done + missed) over tasks dated in [since, until]; open and skipped tasks don't count."""
        done = missed = 0
        for t in self.tasks.list(template_id=template_id):
            if (since and t.created_for < since) or (until and t.created_for > until):
                continue
            done += t.status is TaskStatus.DONE
            missed += t.status is TaskStatus.MISSED
        return None if done + missed == 0 else done / (done + missed)

    def habits(self, as_of: datetime | None = None) -> list[HabitStats]:
        """Per-habit streaks and rates for every template that has tasks, by name."""
        at = _at(as_of)
        by_template: dict[str, list[Task]] = defaultdict(list)
        for t in self.tasks.list():
            by_template[t.template_id].append(t)
        out = []
        for template_id, tasks in by_template.items():
            results = periods(tasks, at, self.tz)
            done = sum(t.status is TaskStatus.DONE for t in tasks)
            missed = sum(t.status is TaskStatus.MISSED for t in tasks)
            latest = max(tasks, key=lambda t: (t.created_for, t.id or 0))
            out.append(HabitStats(
                template_id, latest.name, current_streak(results), best_streak(results),
                None if done + missed == 0 else done / (done + missed), done, missed,
            ))
        return sorted(out, key=lambda h: h.name.lower())


def _at(as_of: datetime | None) -> datetime:
    if as_of is None:
        return datetime.now(UTC)
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError(f"as_of must be timezone-aware, got {as_of!r}")
    return as_of.astimezone(UTC)
