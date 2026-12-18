"""collect: bring completions back from the sinks and mark those tasks done.

For each healthy sink, `collect(since)` reports ticked tasks (since the last
collect run). For each one:

- an unknown task id is reported (a line copied from elsewhere, or a reset db)
- an already-done task is left alone, so re-collecting is idempotent and a task
  done from the CLI isn't changed by its tick
- a skipped task is reported, not changed
- a tick made before the task expired counts, even if the task has since been
  marked missed; a tick after expiry is reported and not counted
- otherwise the task becomes done, stamped with the tick time and its streak
  bonus (`bonus_for`; by default `Scorer.bonus_for_completion`, see `app/scoring.py`)

Unticks: if a sink can say which tasks it shows unticked (`shown_open`), a done
task shown unticked in a note edited after it was done is **reported, not
undone**; the next note update ticks it again.

populate runs this first, so one run does both. `dry_run=True` changes nothing.
`circadia done` uses the same `apply_completion`, so a task scores the same
however it's ticked.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.data_models.habit import Task, TaskStatus
from app.settings import Settings
from app.sinks import Sink, build_sinks
from app.storage import Run, RunRepository, TaskRepository

RUN_KIND = "collect"

BonusFn = Callable[[Task, datetime], int]


def no_bonus(task: Task, completed_at: datetime) -> int:
    return 0


@dataclass(frozen=True)
class CollectReport:
    started_at: datetime
    dry_run: bool
    done: tuple[Task, ...] = ()  # tasks marked done this run (as they'd be, in a dry run)
    notices: tuple[str, ...] = ()  # unticks, late ticks: worth telling you, not errors
    errors: tuple[str, ...] = ()  # sink problems, unknown ids

    @property
    def ok(self) -> bool:
        return not self.errors

    def summary(self) -> list[str]:
        verb = "would mark" if self.dry_run else "marked"
        lines = [f"{'Dry run: ' if self.dry_run else ''}collect {verb} {len(self.done)} task(s) done"]
        lines += [f"  ✓ {t.label} ({t.period_key})" for t in self.done]
        lines += [f"  · {n}" for n in self.notices]
        lines += [f"  ! {e}" for e in self.errors]
        return lines


def collect(
    settings: Settings,
    conn: sqlite3.Connection,
    *,
    now: datetime | None = None,
    dry_run: bool = False,
    sinks: Sequence[Sink] | None = None,
    bonus_for: BonusFn | None = None,
    tz: ZoneInfo | None = None,
) -> CollectReport:
    now = (now or datetime.now(UTC)).astimezone(UTC)
    if sinks is None:
        sinks = build_sinks(settings.circadia.sinks, settings.sinks)
    tasks, runs = TaskRepository(conn), RunRepository(conn)
    if bonus_for is None:
        from app.scoring import Scorer

        bonus_for = Scorer(conn, tz).bonus_for_completion
    last = runs.last(RUN_KIND)
    since = last.started_at if last else None

    done: list[Task] = []
    notices: list[str] = []
    errors: list[str] = []
    for sink in sinks:
        problems = sink.check()
        if problems:
            errors += [f"sink {sink.name}: {p}" for p in problems]
            continue
        try:
            completions = sink.collect(since)
            shown_open = sink.shown_open(since) if hasattr(sink, "shown_open") else {}
        except Exception as e:
            errors.append(f"sink {sink.name}: collect failed: {type(e).__name__}: {e}")
            continue

        for c in completions:
            task = tasks.get(c.task_id)
            if task is None:
                errors.append(f"sink {sink.name}: ticked task {c.task_id} isn't in the database; ignored")
                continue
            if any(t.id == task.id for t in done):
                continue
            outcome = apply_completion(tasks, task, c.completed_at, via=sink.name, bonus_for=bonus_for, dry_run=dry_run)
            if outcome.task is not None:
                done.append(outcome.task)
            elif outcome.notice:
                notices.append(outcome.notice)

        for task_id, seen_at in shown_open.items():
            task = tasks.get(task_id)
            if (
                task is not None
                and task.status is TaskStatus.DONE
                and task.completed_at is not None
                and seen_at > task.completed_at
            ):
                notices.append(
                    f"{task.label} ({task.period_key}) was unticked in {sink.name}; it stays done "
                    "and will be ticked again on the next note update"
                )

    report = CollectReport(now, dry_run, tuple(done), tuple(notices), tuple(errors))
    if not dry_run:
        runs.record(Run(RUN_KIND, now, now, collected=len(done), errors=report.errors + report.notices))
    return report


@dataclass(frozen=True)
class Outcome:
    task: Task | None = None  # the task, now done (None if nothing changed)
    notice: str = ""  # why not, when it's worth saying (already done says nothing)


def apply_completion(
    tasks: TaskRepository,
    task: Task,
    completed_at: datetime,
    *,
    via: str,
    bonus_for: BonusFn,
    dry_run: bool = False,
) -> Outcome:
    """The one way a task becomes done, whether ticked in a sink or with `circadia done`.

    Already done → nothing. Skipped → notice. Completed at/after expiry → notice,
    not counted. Otherwise done, stamped with the time, where it came from and
    its streak bonus.
    """
    if task.status is TaskStatus.DONE:
        return Outcome()
    where = f" in {via}" if via != "cli" else ""
    if task.status is TaskStatus.SKIPPED:
        return Outcome(notice=f"{task.label} ({task.period_key}) was skipped; its tick{where} is ignored")
    if completed_at >= task.expires_at:
        return Outcome(notice=f"{task.label} ({task.period_key}) was ticked{where} after it expired; not counted")
    bonus = bonus_for(task, completed_at)
    if dry_run:
        return Outcome(replace(task, status=TaskStatus.DONE, completed_at=completed_at,
                               completed_via=via, bonus_awarded=bonus))
    return Outcome(tasks.mark_done(task.id, completed_at, bonus, via=via))
