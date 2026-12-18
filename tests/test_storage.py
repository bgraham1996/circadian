"""Migrations and the SQLite repositories, on in-memory / tmp databases."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.data_models.habit import HabitTemplate, Task, TaskStatus
from app.storage import (
    EntryKind,
    Run,
    RunRepository,
    ScoreRepository,
    TaskRepository,
    TaskStateError,
    open_db,
)
from app.storage.db import MIGRATIONS
from libs.db import MigrationError, connect, current_version, migrate

LONDON = ZoneInfo("Europe/London")
NOW = datetime(2026, 12, 18, 9, 0, tzinfo=LONDON)
TEMPLATE = HabitTemplate.from_dict({
    "version": 1, "id": "read", "name": "Read", "schedule": {"period": "day"},
    "scoring": {"mode": "timer", "target_minutes": 30, "points": 2, "streak_length": 3, "streak_bonus": 5},
})


def make_task(template=TEMPLATE, day=date(2026, 12, 18), instance=0) -> Task:
    return Task.from_template(
        template, day.isoformat(), instance,
        created_for=day, expires_at=datetime.combine(day + timedelta(days=1), datetime.min.time(), tzinfo=LONDON),
    )


@pytest.fixture
def conn():
    c = open_db()
    yield c
    c.close()


@pytest.fixture
def tasks(conn):
    return TaskRepository(conn)


# --------------------------------------------------------------------------- #
# Migrations
# --------------------------------------------------------------------------- #


def test_migrations_apply_once():
    c = connect()
    assert migrate(c, MIGRATIONS) == [1, 2]
    assert migrate(c, MIGRATIONS) == []
    assert current_version(c) == 2
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"tasks", "score_entries", "runs", "schema_version"} <= tables


def test_open_db_creates_the_folder_and_file(tmp_path):
    path = tmp_path / "deep" / "circadia.db"
    c = open_db(path)
    c.close()
    assert path.is_file()
    c = open_db(path)  # reopening doesn't re-run migrations
    assert current_version(c) == 2
    c.close()


def test_failed_migration_rolls_back(tmp_path):
    (tmp_path / "001_ok.sql").write_text("CREATE TABLE a (x INTEGER);")
    (tmp_path / "002_bad.sql").write_text("CREATE TABLE b (x INTEGER); INSERT INTO nope VALUES (1);")
    c = connect()
    with pytest.raises(MigrationError, match="002_bad.sql"):
        migrate(c, tmp_path)
    assert current_version(c) == 1
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "a" in tables and "b" not in tables


@pytest.mark.parametrize("names", [["1_init.sql"], ["001_Init.sql"], ["001_a.sql", "001_b.sql"]])
def test_bad_migration_names(tmp_path, names):
    for n in names:
        (tmp_path / n).write_text("SELECT 1;")
    with pytest.raises(MigrationError):
        migrate(connect(), tmp_path)


# --------------------------------------------------------------------------- #
# Tasks
# --------------------------------------------------------------------------- #


def test_create_and_round_trip(tasks):
    stored, created = tasks.create_if_absent(make_task(), NOW)
    assert created
    assert stored.id is not None
    again = tasks.get(stored.id)
    assert again == stored
    assert again.name == "Read"
    assert again.points == 2
    assert again.scoring == TEMPLATE.scoring
    assert again.template_hash == TEMPLATE.content_hash()
    assert again.status is TaskStatus.OPEN
    assert again.expires_at == datetime(2026, 12, 19, 0, 0, tzinfo=UTC)  # London is GMT in December
    assert again.label == "Read (30 min)"


def test_unique_key_blocks_duplicates(tasks):
    first, _ = tasks.create_if_absent(make_task(), NOW)
    second, created = tasks.create_if_absent(make_task(), NOW + timedelta(hours=1))
    assert not created
    assert second == first
    assert len(tasks.list()) == 1


def test_existing_task_is_not_changed_by_a_template_edit(tasks):
    first, _ = tasks.create_if_absent(make_task(), NOW)
    edited = replace(TEMPLATE, name="Read fiction", scoring=replace(TEMPLATE.scoring, points=10))
    same, created = tasks.create_if_absent(make_task(edited), NOW)
    assert not created
    assert (same.name, same.points, same.template_hash) == ("Read", 2, TEMPLATE.content_hash())
    # a new period picks up the edit
    new, _ = tasks.create_if_absent(make_task(edited, day=date(2026, 12, 19)), NOW)
    assert (new.name, new.points) == ("Read fiction", 10)
    assert new.template_hash != same.template_hash


def test_list_filters(tasks):
    walk = replace(TEMPLATE, id="walk", name="Walk")
    tasks.create_if_absent(make_task(day=date(2026, 12, 17)), NOW)
    t18, _ = tasks.create_if_absent(make_task(), NOW)
    tasks.create_if_absent(make_task(walk), NOW)
    tasks.mark_done(t18.id, NOW)

    assert len(tasks.list()) == 3
    assert [t.template_id for t in tasks.list(day=date(2026, 12, 18))] == ["read", "walk"]
    assert [t.period_key for t in tasks.list(template_id="read")] == ["2026-12-17", "2026-12-18"]
    assert [t.id for t in tasks.list(status=TaskStatus.DONE)] == [t18.id]
    assert [t.template_id for t in tasks.list(day=date(2026, 12, 18), status=TaskStatus.OPEN)] == ["walk"]
    assert len(tasks.list(period_key="2026-12-17")) == 1


def test_overdue(tasks):
    old, _ = tasks.create_if_absent(make_task(day=date(2026, 12, 17)), NOW)  # expires 18th 00:00
    tasks.create_if_absent(make_task(), NOW)  # expires 19th 00:00
    assert [t.id for t in tasks.overdue(NOW)] == [old.id]
    assert tasks.overdue(datetime(2026, 12, 17, 23, 59, tzinfo=LONDON)) == []
    assert tasks.overdue(datetime(2026, 12, 18, 0, 0, tzinfo=LONDON))[0].id == old.id  # boundary inclusive


def test_mark_done(tasks):
    t, _ = tasks.create_if_absent(make_task(), NOW)
    done = tasks.mark_done(t.id, NOW, bonus=5)
    assert done.status is TaskStatus.DONE
    assert done.completed_at == NOW
    assert done.bonus_awarded == 5
    # idempotent: a second report doesn't move the time or bonus
    assert tasks.mark_done(t.id, NOW + timedelta(hours=2), bonus=0) == done


def test_missed_then_done_is_allowed(tasks):
    t, _ = tasks.create_if_absent(make_task(), NOW)
    assert tasks.mark_missed(t.id).status is TaskStatus.MISSED
    assert tasks.mark_missed(t.id).status is TaskStatus.MISSED
    assert tasks.mark_done(t.id, NOW).status is TaskStatus.DONE


def test_done_cannot_become_missed(tasks):
    t, _ = tasks.create_if_absent(make_task(), NOW)
    tasks.mark_done(t.id, NOW)
    with pytest.raises(TaskStateError):
        tasks.mark_missed(t.id)


def test_skipped_cannot_be_done(tasks, conn):
    t, _ = tasks.create_if_absent(replace(make_task(), status=TaskStatus.SKIPPED), NOW)
    with pytest.raises(TaskStateError):
        tasks.mark_done(t.id, NOW)


def test_set_sink_ref(tasks):
    t, _ = tasks.create_if_absent(make_task(), NOW)
    t = tasks.set_sink_ref(t.id, "obsidian", "Habits/2026-12-18.md")
    assert (t.sink, t.sink_ref) == ("obsidian", "Habits/2026-12-18.md")


def test_unknown_task_id(tasks):
    assert tasks.get(999) is None
    with pytest.raises(KeyError):
        tasks.mark_done(999, NOW)


def test_naive_datetimes_rejected(tasks):
    with pytest.raises(ValueError, match="timezone-aware"):
        tasks.create_if_absent(make_task(), datetime(2026, 12, 18, 9))


def test_status_check_constraint(conn):
    import sqlite3
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO tasks (template_id, name, period_key, instance, created_for, created_at_utc,"
            " expires_at_utc, points, scoring, status) VALUES ('a','A','k',0,'2026-12-18','x','y',1,'{}','late')"
        )


# --------------------------------------------------------------------------- #
# Score entries and runs
# --------------------------------------------------------------------------- #


def test_score_entries(conn):
    scores = ScoreRepository(conn)
    e1 = scores.add_entry(EntryKind.USED, -5, NOW, "coffee")
    scores.add_entry(EntryKind.ADJUST, 3, NOW + timedelta(days=1))
    assert e1.id is not None
    assert [e.points for e in scores.list()] == [-5, 3]
    assert scores.list(since=NOW + timedelta(hours=1))[0].kind is EntryKind.ADJUST
    assert scores.total() == -2
    assert scores.total(until=NOW + timedelta(hours=1)) == -5


def test_used_entries_must_be_negative(conn):
    with pytest.raises(ValueError, match="negative"):
        ScoreRepository(conn).add_entry(EntryKind.USED, 5, NOW)


def test_runs(conn):
    runs = RunRepository(conn)
    assert runs.last("populate") is None
    runs.record(Run("populate", NOW, NOW + timedelta(seconds=2), created=3, sent=3))
    second = runs.record(Run("populate", NOW + timedelta(days=1), errors=("sink obsidian: vault missing",)))
    runs.record(Run("collect", NOW + timedelta(days=2), collected=2))
    last = runs.last("populate")
    assert last == second
    assert last.errors == ("sink obsidian: vault missing",)
    assert last.finished_at is None


def test_live_and_has_any(tasks):
    old, _ = tasks.create_if_absent(make_task(day=date(2026, 12, 17)), NOW)  # expired at 18th 00:00
    today, _ = tasks.create_if_absent(make_task(), NOW)
    walk, _ = tasks.create_if_absent(make_task(replace(TEMPLATE, id="walk")), NOW)
    tasks.mark_done(today.id, NOW)
    tasks.mark_missed(walk.id)
    assert [t.id for t in tasks.live(NOW)] == [today.id]  # done counts as live; missed and expired don't
    assert tasks.has_any("read") and tasks.has_any("walk") and not tasks.has_any("nope")
