"""populate: first run, idempotence, catch-up, inactive templates, edits, sinks, dry run."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.data_models.habit import TaskStatus
from app.populate import populate
from app.settings import settings_from_dict
from app.sinks import MemorySink
from app.storage import RunRepository, TaskRepository, open_db

LONDON = ZoneInfo("Europe/London")


def ldn(y, m, d, hh=9, mm=0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=LONDON)


def habit(id, period="day", on=(), create_at="00:30", points=1, active=True, name=None):
    return {
        "version": 1, "id": id, "name": name or id.title(), "active": active,
        "schedule": {"period": period, "on": list(on), "create_at": create_at},
        "scoring": {"points": points},
    }


class World:
    """A templates folder, a database and a memory sink, with populate wired up."""

    def __init__(self, tmp_path):
        self.dir = tmp_path / "habits"
        self.dir.mkdir()
        self.conn = open_db()
        self.sink = MemorySink()
        self.settings = settings_from_dict({"circadia": {"templates_dir": str(self.dir), "sinks": ["memory"]}})
        self.tasks = TaskRepository(self.conn)

    def write(self, data, name=None):
        (self.dir / f"{name or data['id']}.json").write_text(json.dumps(data))

    def run(self, now, **kw):
        kw.setdefault("sinks", [self.sink])
        return populate(self.settings, self.conn, now=now, tz=LONDON, **kw)


@pytest.fixture
def world(tmp_path):
    w = World(tmp_path)
    yield w
    w.conn.close()


def test_first_run_creates_live_tasks_and_sends_them(world):
    world.write(habit("vitamins"))
    world.write(habit("review", period="week", on=["mon", "fri"], create_at="06:00", points=3))
    report = world.run(ldn(2026, 12, 18))  # Friday
    assert report.ok, report.errors
    assert sorted((t.template_id, t.period_key, t.instance) for t in report.created) == [
        ("review", "2026-W51", 0), ("review", "2026-W51", 1), ("vitamins", "2026-12-18", 0),
    ]
    assert report.missed == ()
    assert report.sent == {"memory": 3}
    assert sorted(world.sink.sent[date(2026, 12, 18)]) == [t.id for t in sorted(report.created, key=lambda t: t.id)]
    stored = world.tasks.list(template_id="review")
    assert all(t.points == 3 and t.sink == "memory" and t.sink_ref for t in stored)


def test_second_run_creates_nothing(world):
    world.write(habit("vitamins"))
    world.run(ldn(2026, 12, 18, 9))
    report = world.run(ldn(2026, 12, 18, 10))
    assert report.created == ()
    assert report.missed == ()
    assert report.sent == {"memory": 1}  # re-sending is safe and keeps the sink current
    assert len(world.tasks.list()) == 1


def test_next_day_expires_yesterday_and_creates_today(world):
    world.write(habit("vitamins"))
    world.run(ldn(2026, 12, 17))
    report = world.run(ldn(2026, 12, 18))
    assert [t.period_key for t in report.created] == ["2026-12-18"]
    assert [t.period_key for t in report.missed] == ["2026-12-17"]
    assert world.tasks.find("vitamins", "2026-12-17", 0).status is TaskStatus.MISSED


def test_done_tasks_are_not_marked_missed(world):
    world.write(habit("vitamins"))
    (t,) = world.run(ldn(2026, 12, 17)).created
    world.tasks.mark_done(t.id, ldn(2026, 12, 17, 10))
    report = world.run(ldn(2026, 12, 18))
    assert report.missed == ()
    assert world.tasks.get(t.id).status is TaskStatus.DONE


def test_catch_up_after_days_off(world):
    world.write(habit("vitamins"))
    world.run(ldn(2026, 12, 14))
    report = world.run(ldn(2026, 12, 18))
    assert [t.period_key for t in report.created] == ["2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"]
    assert sorted(t.period_key for t in report.missed) == ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17"]
    # the sink gets today's note, not a week of notes
    assert list(world.sink.sent) == [date(2026, 12, 14), date(2026, 12, 18)]
    assert [world.tasks.get(i).period_key for i in world.sink.sent[date(2026, 12, 18)]] == ["2026-12-18"]


def test_new_template_does_not_get_a_backlog(world):
    world.write(habit("vitamins"))
    world.run(ldn(2026, 12, 14))
    world.write(habit("walk"))
    report = world.run(ldn(2026, 12, 18))
    assert [t.period_key for t in report.created if t.template_id == "walk"] == ["2026-12-18"]


def test_inactive_template_is_skipped(world):
    world.write(habit("vitamins"))
    world.write(habit("paused", active=False))
    report = world.run(ldn(2026, 12, 18))
    assert report.templates == 1
    assert [t.template_id for t in report.created] == ["vitamins"]


def test_template_edit_does_not_change_existing_tasks(world):
    world.write(habit("vitamins", points=1))
    world.run(ldn(2026, 12, 17))
    world.write(habit("vitamins", points=5, name="Vitamins and fish oil"))
    world.run(ldn(2026, 12, 17, 12))
    old = world.tasks.find("vitamins", "2026-12-17", 0)
    assert (old.points, old.name) == (1, "Vitamins")
    world.run(ldn(2026, 12, 18))
    new = world.tasks.find("vitamins", "2026-12-18", 0)
    assert (new.points, new.name) == (5, "Vitamins and fish oil")


def test_bad_template_is_reported_not_fatal(world):
    world.write(habit("vitamins"))
    (world.dir / "broken.json").write_text("{ nope")
    report = world.run(ldn(2026, 12, 18))
    assert len(report.created) == 1
    assert any("broken.json" in e and "not valid JSON" in e for e in report.errors)
    assert not report.ok


def test_missing_templates_folder(world, tmp_path):
    world.settings = settings_from_dict({"circadia": {"templates_dir": str(tmp_path / "nope"), "sinks": ["memory"]}})
    report = world.run(ldn(2026, 12, 18))
    assert report.created == ()
    assert any("doesn't exist" in e for e in report.errors)


class FailingSink(MemorySink):
    name = "flaky"

    def __init__(self):
        super().__init__()
        self.fail = True

    def send(self, day, tasks):
        if self.fail:
            raise OSError("vault is on an unmounted drive")
        return super().send(day, tasks)


def test_failing_sink_keeps_tasks_and_retries_next_run(world):
    world.write(habit("vitamins"))
    flaky = FailingSink()
    report = world.run(ldn(2026, 12, 18, 9), sinks=[flaky, world.sink])
    assert len(report.created) == 1
    assert report.sent == {"memory": 1}
    assert any("sink flaky: send failed: OSError" in e for e in report.errors)
    assert len(world.tasks.list()) == 1  # not rolled back

    flaky.fail = False
    report = world.run(ldn(2026, 12, 18, 10), sinks=[flaky, world.sink])
    assert report.ok
    assert report.sent == {"flaky": 1, "memory": 1}


class UnhealthySink(MemorySink):
    name = "unhealthy"

    def check(self):
        return ["vault_path: /nowhere isn't a folder"]


def test_sink_with_check_problems_is_not_sent_to(world):
    world.write(habit("vitamins"))
    unhealthy = UnhealthySink()
    report = world.run(ldn(2026, 12, 18), sinks=[unhealthy])
    assert unhealthy.sent == {}
    assert "sink unhealthy: vault_path: /nowhere isn't a folder" in report.errors


def test_runs_are_recorded(world):
    world.write(habit("vitamins"))
    world.run(ldn(2026, 12, 17))
    world.run(ldn(2026, 12, 18))
    last = RunRepository(world.conn).last("populate")
    assert last.started_at == ldn(2026, 12, 18).astimezone(UTC)
    assert (last.created, last.missed, last.sent) == (1, 1, 1)


def test_dry_run_changes_nothing(world):
    world.write(habit("vitamins"))
    world.run(ldn(2026, 12, 14))
    report = world.run(ldn(2026, 12, 18), dry_run=True)
    assert report.dry_run
    assert [t.period_key for t in report.created] == ["2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"]
    assert all(t.id is None for t in report.created)
    assert len(report.missed) == 4  # the 14th (overdue) + 15th-17th (created already expired)
    assert report.sent == {"memory": 1}
    # nothing written: one task, still open, one run, nothing new sent
    assert [(t.period_key, t.status) for t in world.tasks.list()] == [("2026-12-14", TaskStatus.OPEN)]
    assert RunRepository(world.conn).last("populate").started_at == ldn(2026, 12, 14).astimezone(UTC)
    assert list(world.sink.sent) == [date(2026, 12, 14)]


def test_summary_lines(world):
    world.write(habit("vitamins"))
    lines = world.run(ldn(2026, 12, 18)).summary()
    assert lines[0] == "collect marked 0 task(s) done"
    assert lines[1] == "1 active template(s); created 1 task(s), 0 missed"
    assert "  + Vitamins (2026-12-18)" in lines
    assert "  sent 1 task(s) to memory" in lines


def test_default_sinks_come_from_settings(world):
    world.write(habit("vitamins"))
    report = populate(world.settings, world.conn, now=ldn(2026, 12, 18), tz=LONDON)
    assert report.sent == {"memory": 1}
