"""populate: the heart of circadia. One run, in order:

0. collect: read ticks back from the sinks first (see `app/collect.py`), so a
   task ticked before it expired is done before step 2 could mark it missed
1. load the templates from `templates_dir`, keeping the active ones (a bad file
   is reported and skipped, never fatal)
2. expire: open tasks past their expiry become `missed`
3. create the due tasks that don't exist yet, snapshotting points and rules.
   Catch-up: if the last populate run was a while ago, the instances created
   since then are made too, and any already expired are marked missed at once
4. send the live tasks (open or done, not expired) to each configured sink and
   store the reference each one hands back
5. record the run in the `runs` table

Running it twice creates nothing new. A failing sink never rolls back task
creation: its error is reported and the next run sends again (sinks must be
safe to re-send to). `dry_run=True` changes nothing anywhere and reports what
would happen, including the text of any note a sink would write (`preview`).

Catch-up only applies to templates that already have tasks: a brand-new
template starts from its live instances rather than a backlog of missed ones.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.collect import CollectReport, collect
from app.data_models.habit import HabitTemplate, Task, load_templates
from app.schedule import due_instances, is_expired, local_zone
from app.settings import Settings
from app.sinks import Sink, build_sinks
from app.storage import Run, RunRepository, TaskRepository

RUN_KIND = "populate"


@dataclass(frozen=True)
class RunReport:
    started_at: datetime
    finished_at: datetime
    dry_run: bool
    templates: int  # active templates used
    created: tuple[Task, ...] = ()  # new tasks (ids are None in a dry run)
    missed: tuple[Task, ...] = ()  # tasks marked missed this run (expired, or created already expired)
    sent: dict[str, int] = field(default_factory=dict)  # sink → tasks sent (or that would be)
    errors: tuple[str, ...] = ()  # bad templates, sink problems; none are fatal
    previews: dict[str, tuple[str, str | None]] = field(default_factory=dict)  # dry run: sink → (where, text)
    collected: CollectReport | None = None  # step 0

    @property
    def ok(self) -> bool:
        return not self.errors and (self.collected is None or self.collected.ok)

    def summary(self) -> list[str]:
        verb = "would create" if self.dry_run else "created"
        lines = self.collected.summary() if self.collected else []
        lines += [
            f"{'Dry run: ' if self.dry_run else ''}{self.templates} active template(s); "
            f"{verb} {len(self.created)} task(s), {len(self.missed)} missed",
        ]
        lines += [f"  + {t.label} ({t.period_key})" for t in self.created]
        lines += [f"  - missed: {t.label} ({t.period_key})" for t in self.missed]
        for name, n in self.sent.items():
            lines.append(f"  {'would send' if self.dry_run else 'sent'} {n} task(s) to {name}")
        lines += [f"  ! {e}" for e in self.errors]
        for name, (where, text) in self.previews.items():
            if text is None:
                lines.append(f"  {name} would not write {where} (nothing to show)")
            else:
                lines.append(f"  {name} would write {where}:")
                lines += [f"    | {line}" for line in text.splitlines()]
        return lines


def populate(
    settings: Settings,
    conn: sqlite3.Connection,
    *,
    now: datetime | None = None,
    dry_run: bool = False,
    sinks: Sequence[Sink] | None = None,
    tz: ZoneInfo | None = None,
) -> RunReport:
    tz = tz or local_zone()
    real_clock = now is None
    now = (now or datetime.now(UTC)).astimezone(UTC)
    if sinks is None:
        sinks = build_sinks(settings.circadia.sinks, settings.sinks)
    tasks, runs = TaskRepository(conn), RunRepository(conn)
    errors: list[str] = []

    # 0. collect ticks first
    collected = collect(settings, conn, now=now, dry_run=dry_run, sinks=sinks, tz=tz)

    # 1. templates
    templates = _load_active(settings, errors)

    # 2. expire overdue open tasks
    missed: list[Task] = []
    done_in_dry_run = {t.id for t in collected.done} if dry_run else set()
    for task in tasks.overdue(now):
        if task.id in done_in_dry_run:
            continue
        missed.append(task if dry_run else tasks.mark_missed(task.id))

    # 3. create due tasks (catching up since the last run)
    last = runs.last(RUN_KIND)
    since = last.started_at if last else None
    created: list[Task] = []
    for template in templates:
        catch_up = since if tasks.has_any(template.id) else None
        for due in due_instances(
            template, now, since=catch_up, week_starts_on=settings.circadia.week_starts_on, tz=tz
        ):
            task = Task.from_template(
                template, due.period_key, due.instance, created_for=due.created_for, expires_at=due.expires_at
            )
            if dry_run:
                if tasks.find(task.template_id, task.period_key, task.instance) is None:
                    created.append(task)
                    if is_expired(task.expires_at, now):
                        missed.append(task)
                continue
            stored, is_new = tasks.create_if_absent(task, now)
            if not is_new:
                continue
            created.append(stored)
            if is_expired(stored.expires_at, now):
                missed.append(tasks.mark_missed(stored.id))

    # 4. send the live tasks to each sink
    day = now.astimezone(tz).date()
    live = tasks.live(now)
    if dry_run:
        live += [t for t in created if not is_expired(t.expires_at, now)]
    sent: dict[str, int] = {}
    previews: dict[str, tuple[str, str | None]] = {}
    for sink in sinks:
        problems = sink.check()
        if problems:
            errors += [f"sink {sink.name}: {p}" for p in problems]
            errors.append(f"sink {sink.name}: not sent; fix the problems above")
            continue
        if dry_run:
            sent[sink.name] = len(live)
            preview = getattr(sink, "preview", None)
            if preview is not None:
                try:
                    previews[sink.name] = preview(day, live)
                except Exception as e:
                    errors.append(f"sink {sink.name}: preview failed: {type(e).__name__}: {e}")
            continue
        try:
            refs = sink.send(day, live)
        except Exception as e:  # a sink failing must not undo task creation
            errors.append(f"sink {sink.name}: send failed: {type(e).__name__}: {e}")
            continue
        sent[sink.name] = len(live)
        by_id = {t.id: t for t in live}
        for task_id, ref in refs.items():
            task = by_id.get(task_id)
            if task is not None and (task.sink, task.sink_ref) != (sink.name, ref):
                tasks.set_sink_ref(task_id, sink.name, ref)

    finished = datetime.now(UTC) if real_clock else now
    report = RunReport(
        started_at=now,
        finished_at=finished,
        dry_run=dry_run,
        templates=len(templates),
        created=tuple(created),
        missed=tuple(missed),
        sent=sent,
        errors=tuple(errors),
        previews=previews,
        collected=collected,
    )

    # 5. record the run
    if not dry_run:
        runs.record(Run(
            RUN_KIND, report.started_at, report.finished_at,
            created=len(created), sent=sum(sent.values()), missed=len(missed), errors=report.errors,
        ))
    return report


def run_populate(dry_run: bool = False, settings: Settings | None = None) -> RunReport:
    """Load the config, open the database and populate: what `circadia populate` will call."""
    from app.settings import load_settings
    from app.storage import open_db

    settings = settings or load_settings()
    conn = open_db(settings.circadia.db_path)
    try:
        return populate(settings, conn, dry_run=dry_run)
    finally:
        conn.close()


def _load_active(settings: Settings, errors: list[str]) -> list[HabitTemplate]:
    folder = settings.circadia.templates_dir
    if not folder.is_dir():
        errors.append(f"templates folder {folder} doesn't exist; no habits to populate")
        return []
    result = load_templates(folder)
    errors += [f"template skipped: {e}" for e in result.errors]
    return list(result.active)


if __name__ == "__main__":  # `uv run python -m app.populate [--dry-run]` until CLI v1 lands
    import sys

    report = run_populate(dry_run="--dry-run" in sys.argv[1:])
    print("\n".join(report.summary()))
    sys.exit(0 if report.ok else 1)
