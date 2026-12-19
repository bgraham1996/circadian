"""The `circadia` command: a thin click layer over populate, collect, scoring and storage.

    circadia                      # = circadia today
    circadia populate [--dry-run] [--at WHEN]
    circadia collect  [--dry-run] [--at WHEN]
    circadia today
    circadia done TASK_ID [--at WHEN]   /   circadia undo TASK_ID
    circadia score
    circadia templates [--all]    /   circadia templates check
    circadia templates enable|disable ID
    circadia config
    circadia tui                  # the live view (Textual)

`--config PATH` (before the command) uses another config file, like
`$CIRCADIA_CONFIG`. Exit codes: 0 ok, 1 something was reported, 2 bad config.
"""

from __future__ import annotations

import os
import sqlite3
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from app.collect import apply_completion, collect
from app.data_models.habit import HabitTemplate, Period, Task, TaskStatus, TemplateError, load_templates
from app.populate import populate
from app.schedule import local_zone, next_due, period_kind, period_of
from app.scoring import Scorer
from app.settings import ENV_VAR, Settings, load_settings
from app.storage import TaskRepository, TaskStateError, open_db
from libs.config import ConfigError


class Env:
    """Settings and the database, loaded only when a command needs them."""

    def __init__(self) -> None:
        self.tz = local_zone()
        self._settings: Settings | None = None
        self._conn: sqlite3.Connection | None = None

    @property
    def settings(self) -> Settings:
        if self._settings is None:
            try:
                self._settings = load_settings()
            except ConfigError as e:
                _console(err=True).print(f"[red]Config error[/red] {_where(e)}")
                for p in e.problems:
                    _console(err=True).print(f"  - {p}", markup=False)
                sys.exit(2)
        return self._settings

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = open_db(self.settings.circadia.db_path)
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()


def _where(e: ConfigError) -> str:
    return f"in {e.source}" if e.source else ""


def _console(err: bool = False) -> Console:
    return Console(stderr=err, highlight=False, soft_wrap=True)


class When(click.ParamType):
    """An ISO date-time (`2026-12-18T09:00` or `2026-12-18 09:00`); local time if no offset."""

    name = "WHEN"

    def convert(self, value, param, ctx):
        if isinstance(value, datetime):
            return value
        try:
            dt = datetime.fromisoformat(value)
        except ValueError:
            self.fail(f"{value!r} isn't a date-time like 2026-12-18T09:00", param, ctx)
        return dt.replace(tzinfo=local_zone()) if dt.tzinfo is None else dt


AT = click.option("--at", type=When(), default=None, help="Pretend it's this time (local unless an offset is given).")
DRY = click.option("--dry-run", is_flag=True, help="Show what would happen; change nothing.")


@click.group(invoke_without_command=True, context_settings={"help_option_names": ["-h", "--help"]})
@click.option("--config", "config_path", type=click.Path(dir_okay=False, path_type=Path), default=None,
              help=f"Config file to use (default: ${ENV_VAR}, then ~/.config/circadia/config.yaml).")
@click.pass_context
def cli(ctx: click.Context, config_path: Path | None) -> None:
    """circadia: habits as tasks, in Obsidian, with streaks and a score."""
    if config_path is not None:
        os.environ[ENV_VAR] = str(config_path)
    env = Env()
    ctx.obj = env
    ctx.call_on_close(env.close)
    if ctx.invoked_subcommand is None:
        ctx.invoke(today)


# --------------------------------------------------------------------------- #
# Runs
# --------------------------------------------------------------------------- #


@cli.command("populate")
@DRY
@AT
@click.pass_obj
def populate_cmd(env: Env, dry_run: bool, at: datetime | None) -> None:
    """Collect ticks, create today's tasks and send them to the sinks (e.g. the Obsidian note)."""
    report = populate(env.settings, env.conn, now=at, dry_run=dry_run, tz=env.tz)
    _print_lines(report.summary())
    sys.exit(0 if report.ok else 1)


@cli.command("collect")
@DRY
@AT
@click.pass_obj
def collect_cmd(env: Env, dry_run: bool, at: datetime | None) -> None:
    """Read ticks back from the sinks and mark those tasks done."""
    report = collect(env.settings, env.conn, now=at, dry_run=dry_run, tz=env.tz)
    _print_lines(report.summary())
    sys.exit(0 if report.ok else 1)


def _print_lines(lines: list[str]) -> None:
    console = _console()
    for line in lines:
        style = "red" if line.lstrip().startswith("!") else None
        console.print(line, style=style, markup=False)


# --------------------------------------------------------------------------- #
# Tasks
# --------------------------------------------------------------------------- #


@cli.command()
@AT
@click.pass_obj
def today(env: Env, at: datetime | None) -> None:
    """Today's tasks (and open ones from longer periods), with their ids for `done`."""
    now = (at or datetime.now(UTC)).astimezone(UTC)
    day = now.astimezone(env.tz).date()
    live = TaskRepository(env.conn).live(now)
    console = _console()
    console.print(f"[bold]Today[/bold] — {fmt_day(day)}    score [bold]{Scorer(env.conn, env.tz).score(now).total}[/bold]")
    if not live:
        console.print("No tasks yet. Add templates to the templates folder (`circadia templates`), "
                      "then run `circadia populate`.", markup=False)
        return
    daily = [t for t in live if period_kind(t.period_key) in (Period.DAY, None)]
    longer = [t for t in live if t not in daily]
    for title, group in (("", daily), ("Longer periods", longer)):
        if not group:
            continue
        table = Table(title=title or None, title_justify="left", show_header=False, box=None, pad_edge=False)
        table.add_column(justify="right", style="dim")
        table.add_column()
        table.add_column()
        for t in group:
            box = "[green]✓[/green]" if t.status is TaskStatus.DONE else "·"
            extra = f"  [dim]{period_phrase(t)}[/dim]" if t in longer else ""
            table.add_row(str(t.id), box, f"{_escape(t.label)}{extra}")
        console.print(table)


@cli.command()
@click.argument("task_id", type=int)
@AT
@click.pass_obj
def done(env: Env, task_id: int, at: datetime | None) -> None:
    """Mark a task done without Obsidian (same scoring as a tick)."""
    when = (at or datetime.now(UTC)).astimezone(UTC)
    tasks = TaskRepository(env.conn)
    task = tasks.get(task_id)
    console = _console()
    if task is None:
        console.print(f"[red]No task {task_id}.[/red] `circadia today` lists today's ids.")
        sys.exit(1)
    if task.status is TaskStatus.DONE:
        console.print(f"{_escape(task.label)} ({task.period_key}) is already done.")
        return
    outcome = apply_completion(tasks, task, when, via="cli", bonus_for=Scorer(env.conn, env.tz).bonus_for_completion)
    if outcome.task is None:
        console.print(outcome.notice, markup=False)
        sys.exit(1)
    bonus = f" (+{outcome.task.bonus_awarded} streak bonus)" if outcome.task.bonus_awarded else ""
    console.print(f"[green]✓[/green] {_escape(task.label)} ({task.period_key}): +{task.points}{bonus}")
    if task.sink:
        console.print(f"[dim]The next populate ticks it in {task.sink}.[/dim]")


@cli.command()
@click.argument("task_id", type=int)
@click.pass_obj
def undo(env: Env, task_id: int) -> None:
    """Undo `done`: the task goes back to open (or missed, if it has expired)."""
    tasks = TaskRepository(env.conn)
    console = _console()
    try:
        task = tasks.undo_done(task_id, datetime.now(UTC))
    except KeyError:
        console.print(f"[red]No task {task_id}.[/red]")
        sys.exit(1)
    except TaskStateError as e:
        console.print(str(e), markup=False)
        sys.exit(1)
    console.print(f"{_escape(task.label)} ({task.period_key}) is {task.status.value} again.")
    if task.sink:
        console.print(f"[yellow]If it's ticked in {task.sink}, untick it there too[/yellow], "
                      "or the next collect will mark it done again.")


# --------------------------------------------------------------------------- #
# Score, templates, config
# --------------------------------------------------------------------------- #


@cli.command()
@click.pass_obj
def score(env: Env) -> None:
    """Total score, what's been earned this week and month, and each habit's streaks."""
    now = datetime.now(UTC)
    scorer = Scorer(env.conn, env.tz)
    total = scorer.score(now).total
    day = now.astimezone(env.tz).date()
    week = period_of(Period.WEEK, day, env.settings.circadia.week_starts_on).start
    month = day.replace(day=1)
    console = _console()
    console.print(f"[bold]Score {total}[/bold]    this week +{total - scorer.score(_start_of(week, env)).total}"
                  f"    this month +{total - scorer.score(_start_of(month, env)).total}")
    habits = scorer.habits(now)
    if not habits:
        console.print("No tasks yet.")
        return
    table = Table(box=None, pad_edge=False)
    for col, justify in (("habit", "left"), ("streak", "right"), ("best", "right"), ("done", "right")):
        table.add_column(col, justify=justify)
    for h in habits:
        rate = "—" if h.completion_rate is None else f"{h.completion_rate:.0%} ({h.done}/{h.done + h.missed})"
        table.add_row(_escape(h.name), str(h.current_streak), str(h.best_streak), rate)
    console.print(table)


def _start_of(d: date, env: Env) -> datetime:
    return datetime.combine(d, datetime.min.time(), tzinfo=env.tz) - timedelta(microseconds=1)


@cli.group(invoke_without_command=True)
@click.option("--all", "show_all", is_flag=True, help="Include inactive templates.")
@click.pass_context
def templates(ctx: click.Context, show_all: bool) -> None:
    """List the habit templates (active ones unless --all)."""
    if ctx.invoked_subcommand is not None:
        return
    env: Env = ctx.obj
    folder = env.settings.circadia.templates_dir
    console = _console()
    if not folder.is_dir():
        console.print(f"Templates folder {folder} doesn't exist yet. Create it and add a habit, e.g. a copy of "
                      "app/habit_templates/base_habit.json.", markup=False)
        sys.exit(1)
    result = load_templates(folder)
    shown = result.templates if show_all else result.active
    now = datetime.now(UTC)
    scorer = Scorer(env.conn, env.tz) if shown else None
    table = Table(box=None, pad_edge=False, title=str(folder), title_justify="left")
    for col in ("id", "name", "when", "next", "streak") + (("active",) if show_all else ()):
        table.add_column(col)
    for t in shown:
        nxt = next_due(t, now, week_starts_on=env.settings.circadia.week_starts_on, tz=env.tz)
        row = [t.id, _escape(t.name), _escape(schedule_phrase(t)),
               fmt_when(nxt, env.tz) if nxt else "—", str(scorer.streak(t.id, now))]
        if show_all:
            row.append("yes" if t.active else "[dim]no[/dim]")
        table.add_row(*row)
    console.print(table if shown else "No templates" + ("" if show_all else " active") + f" in {folder}.")
    for e in result.errors:
        console.print(f"[red]![/red] {_escape(str(e))}")
    sys.exit(1 if result.errors else 0)


@templates.command("check")
@click.pass_obj
def templates_check(env: Env) -> None:
    """Validate every template file and report each problem."""
    folder = env.settings.circadia.templates_dir
    console = _console()
    if not folder.is_dir():
        console.print(f"Templates folder {folder} doesn't exist.", markup=False)
        sys.exit(1)
    result = load_templates(folder)
    for t in result.templates:
        console.print(f"[green]ok[/green]  {t.source_path.name}  ({t.id}{'' if t.active else ', inactive'})")
    for e in result.errors:
        console.print(f"[red]bad[/red] {e.source.name if e.source else '?'}")
        for p in e.problems:
            console.print(f"      - {p}", markup=False)
    console.print(f"{len(result.templates)} ok, {len(result.errors)} with problems")
    sys.exit(1 if result.errors else 0)


@templates.command("enable")
@click.argument("template_id")
@click.pass_obj
def templates_enable(env: Env, template_id: str) -> None:
    """Make a template active: the next populate creates its tasks again."""
    _set_active(env, template_id, True)


@templates.command("disable")
@click.argument("template_id")
@click.pass_obj
def templates_disable(env: Env, template_id: str) -> None:
    """Make a template inactive: the next populate stops creating its tasks (existing ones stay)."""
    _set_active(env, template_id, False)


def _set_active(env: Env, template_id: str, active: bool) -> None:
    from app.template_files import find_template, set_active

    folder = env.settings.circadia.templates_dir
    console = _console()
    template = find_template(load_templates(folder), template_id) if folder.is_dir() else None
    if template is None:
        console.print(f"[red]No template '{_escape(template_id)}'[/red] in {folder}. "
                      "`circadia templates --all` lists them.")
        sys.exit(1)
    if template.active is active:
        console.print(f"{_escape(template.name)} is already {'active' if active else 'inactive'}.")
        return
    try:
        set_active(template, active)
    except TemplateError as e:
        console.print(f"[red]Couldn't change it:[/red] {_escape(str(e))}")
        sys.exit(1)
    state = "active: the next populate creates its tasks" if active else \
        "inactive: the next populate stops creating its tasks (open ones stay)"
    console.print(f"{_escape(template.name)} is now {state}.")


@cli.command()
@click.pass_obj
def tui(env: Env) -> None:
    """Open the live view: today's tasks, streaks and score; tick tasks with space."""
    from app.tui import run  # lazy: keep plain CLI commands from importing Textual

    run(env.settings, env.conn, env.tz)


@cli.command("config")
@click.pass_obj
def config_cmd(env: Env) -> None:
    """The effective settings and where each one came from."""
    s = env.settings
    console = _console()
    console.print(f"Config file: {s.source or 'none (all defaults)'}", markup=False)
    table = Table(box=None, pad_edge=False)
    for col in ("setting", "value", "from"):
        table.add_column(col)
    for key, value, origin in s.explain():
        table.add_row(key, _escape(str(value)), origin if origin == "file" else f"[dim]{origin}[/dim]")
    console.print(table)
    for sink_name in s.circadia.sinks:
        from app.sinks import build_sinks

        (sink,) = build_sinks([sink_name], s.sinks)
        problems = sink.check()
        status = "[green]ok[/green]" if not problems else "[red]" + "; ".join(_escape(p) for p in problems) + "[/red]"
        console.print(f"sink {sink_name}: {status}")


# --------------------------------------------------------------------------- #
# Formatting
# --------------------------------------------------------------------------- #


def _escape(text: str) -> str:
    return text.replace("[", r"\[")


def fmt_day(d: date) -> str:
    return f"{d.strftime('%a')} {d.day} {d.strftime('%b')}"


def fmt_when(dt: datetime, tz) -> str:
    local = dt.astimezone(tz)
    return f"{fmt_day(local.date())} {local.strftime('%H:%M')}"


def period_phrase(task: Task) -> str:
    word = {Period.WEEK: "this week", Period.MONTH: "this month", Period.QUARTER: "this quarter",
            Period.YEAR: "this year"}.get(period_kind(task.period_key), "")
    return f"{word}, from {fmt_day(task.created_for)}" if word else ""


def schedule_phrase(t: HabitTemplate) -> str:
    s = t.schedule
    at = s.create_at.strftime("%H:%M")
    if s.period is Period.DAY:
        return f"daily {at}"
    on = ", ".join(str(x) for x in s.on) if s.on else "start"
    return f"{s.period.value}: {on} at {at}"


def main() -> None:
    cli(prog_name="circadia")


if __name__ == "__main__":
    main()
