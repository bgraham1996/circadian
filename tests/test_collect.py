"""collect: ticks → done, idempotence, expiry, unticks, the Obsidian scan, and the loop via populate."""

from __future__ import annotations

import json
import os
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.collect import collect
from app.data_models.habit import TaskStatus
from app.populate import populate
from app.settings import settings_from_dict
from app.sinks import MemorySink, ObsidianSettings, ObsidianSink
from app.storage import RunRepository, TaskRepository, open_db

LONDON = ZoneInfo("Europe/London")


def ldn(y, m, d, hh=9, mm=0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=LONDON)


def habit(id, period="day", on=(), create_at="00:30"):
    return {"version": 1, "id": id, "name": id.title(), "schedule": {"period": period, "on": list(on), "create_at": create_at}}


def set_mtime(path, when: datetime):
    ts = when.timestamp()
    os.utime(path, (ts, ts))


# --------------------------------------------------------------------------- #
# With the memory sink: the rules
# --------------------------------------------------------------------------- #


class World:
    def __init__(self, tmp_path, sinks=("memory",), vault=None):
        self.dir = tmp_path / "templates"
        self.dir.mkdir()
        raw = {"circadia": {"templates_dir": str(self.dir), "sinks": list(sinks)}}
        if vault:
            raw["sinks"] = {"obsidian": {"vault_path": str(vault)}}
        self.settings = settings_from_dict(raw)
        self.conn = open_db()
        self.tasks = TaskRepository(self.conn)
        self.sink = MemorySink()

    def write(self, data):
        (self.dir / f"{data['id']}.json").write_text(json.dumps(data))

    def sinks(self):
        return [self.sink] if self.settings.circadia.sinks == ("memory",) else None

    def populate(self, now, **kw):
        return populate(self.settings, self.conn, now=now, tz=LONDON, sinks=self.sinks(), **kw)

    def collect(self, now, **kw):
        return collect(self.settings, self.conn, now=now, sinks=self.sinks(), **kw)


@pytest.fixture
def world(tmp_path):
    w = World(tmp_path)
    w.write(habit("vitamins"))
    yield w
    w.conn.close()


def test_tick_marks_done(world):
    (t,) = world.populate(ldn(2026, 12, 18)).created
    world.sink.tick(t.id, ldn(2026, 12, 18, 10))
    report = world.collect(ldn(2026, 12, 18, 11))
    assert [x.id for x in report.done] == [t.id]
    stored = world.tasks.get(t.id)
    assert stored.status is TaskStatus.DONE
    assert stored.completed_at == ldn(2026, 12, 18, 10)


def test_recollect_is_idempotent(world):
    (t,) = world.populate(ldn(2026, 12, 18)).created
    world.sink.tick(t.id, ldn(2026, 12, 18, 10))
    world.collect(ldn(2026, 12, 18, 11))
    report = world.collect(ldn(2026, 12, 18, 12))
    assert report.done == ()
    assert world.tasks.get(t.id).completed_at == ldn(2026, 12, 18, 10)


def test_done_elsewhere_is_left_alone(world):
    (t,) = world.populate(ldn(2026, 12, 18)).created
    world.tasks.mark_done(t.id, ldn(2026, 12, 18, 8))  # e.g. `circadia done`
    world.sink.tick(t.id, ldn(2026, 12, 18, 10))
    assert world.collect(ldn(2026, 12, 18, 11)).done == ()
    assert world.tasks.get(t.id).completed_at == ldn(2026, 12, 18, 8)


def test_tick_before_expiry_counts_even_if_already_missed(world):
    (t,) = world.populate(ldn(2026, 12, 18)).created
    world.tasks.mark_missed(t.id)
    world.sink.tick(t.id, ldn(2026, 12, 18, 23, 50))  # expiry is 19th 00:30
    report = world.collect(ldn(2026, 12, 19, 9))
    assert [x.id for x in report.done] == [t.id]
    assert world.tasks.get(t.id).status is TaskStatus.DONE


def test_tick_after_expiry_is_reported_not_counted(world):
    (t,) = world.populate(ldn(2026, 12, 18)).created
    world.sink.tick(t.id, ldn(2026, 12, 19, 0, 31))
    report = world.collect(ldn(2026, 12, 19, 9))
    assert report.done == ()
    assert any("after it expired" in n for n in report.notices)
    assert world.tasks.get(t.id).status is TaskStatus.OPEN


def test_skipped_task_tick_is_reported(world):
    (t,) = world.populate(ldn(2026, 12, 18)).created
    world.conn.execute("UPDATE tasks SET status = 'skipped' WHERE id = ?", (t.id,))
    world.conn.commit()
    world.sink.tick(t.id, ldn(2026, 12, 18, 10))
    report = world.collect(ldn(2026, 12, 18, 11))
    assert report.done == ()
    assert any("was skipped" in n for n in report.notices)


def test_unknown_task_id_is_an_error(world):
    world.populate(ldn(2026, 12, 18))
    world.sink.sent[date(2026, 12, 18)][999] = None  # a line for a task the db doesn't know
    world.sink.tick(999, ldn(2026, 12, 18, 10))
    report = world.collect(ldn(2026, 12, 18, 11))
    assert any("999 isn't in the database" in e for e in report.errors)


def test_untick_is_reported_not_undone(world):
    (t,) = world.populate(ldn(2026, 12, 18)).created
    world.sink.tick(t.id, ldn(2026, 12, 18, 10))
    world.collect(ldn(2026, 12, 18, 11))
    world.sink.untick(t.id, at=ldn(2026, 12, 18, 12))
    report = world.collect(ldn(2026, 12, 18, 13))
    assert any("was unticked" in n for n in report.notices)
    assert world.tasks.get(t.id).status is TaskStatus.DONE


def test_done_elsewhere_then_shown_open_is_not_an_untick(world):
    (t,) = world.populate(ldn(2026, 12, 18, 9)).created
    world.tasks.mark_done(t.id, ldn(2026, 12, 18, 10))  # note still shows it open, from 09:00
    report = world.collect(ldn(2026, 12, 18, 11))
    assert not any("unticked" in n for n in report.notices)


def test_dry_run_changes_nothing(world):
    (t,) = world.populate(ldn(2026, 12, 18)).created
    world.sink.tick(t.id, ldn(2026, 12, 18, 10))
    report = world.collect(ldn(2026, 12, 18, 11), dry_run=True)
    assert [x.status for x in report.done] == [TaskStatus.DONE]
    assert world.tasks.get(t.id).status is TaskStatus.OPEN
    assert RunRepository(world.conn).last("collect").started_at < ldn(2026, 12, 18, 11)  # populate's own collect


def test_bonus_hook(world):
    (t,) = world.populate(ldn(2026, 12, 18)).created
    world.sink.tick(t.id, ldn(2026, 12, 18, 10))
    world.collect(ldn(2026, 12, 18, 11), bonus_for=lambda task, at: 7)
    assert world.tasks.get(t.id).bonus_awarded == 7


def test_populate_collects_before_expiring(world):
    (t,) = world.populate(ldn(2026, 12, 18)).created
    world.sink.tick(t.id, ldn(2026, 12, 18, 22))
    report = world.populate(ldn(2026, 12, 19))  # the 18th's task expired at 00:30
    assert [x.id for x in report.collected.done] == [t.id]
    assert report.missed == ()
    assert world.tasks.get(t.id).status is TaskStatus.DONE


def test_collect_run_is_recorded(world):
    (t,) = world.populate(ldn(2026, 12, 18)).created
    world.sink.tick(t.id, ldn(2026, 12, 18, 10))
    world.collect(ldn(2026, 12, 18, 11))
    last = RunRepository(world.conn).last("collect")
    assert (last.started_at, last.collected) == (ldn(2026, 12, 18, 11).astimezone(UTC), 1)


# --------------------------------------------------------------------------- #
# The Obsidian scan
# --------------------------------------------------------------------------- #


@pytest.fixture
def vault(tmp_path):
    v = tmp_path / "vault"
    (v / ".obsidian").mkdir(parents=True)
    (v / "Habits").mkdir()
    return v


def write_note(vault, day, lines, mtime):
    path = vault / f"Habits/H-{day.isoformat()}.md"
    body = "\n".join(lines)
    path.write_text(f"# x\n<!-- circadia:start -->\n{body}\n<!-- circadia:end -->\n")
    set_mtime(path, mtime)
    return path


def test_scan_reads_ticks_with_mtime(vault):
    write_note(vault, date(2026, 12, 18), ["- [x] A <!-- task:1 -->", "- [ ] B <!-- task:2 -->", "- [x] mine"],
               ldn(2026, 12, 18, 10))
    sink = ObsidianSink(ObsidianSettings(vault_path=vault), tz=LONDON)
    assert [(c.task_id, c.completed_at) for c in sink.collect()] == [(1, ldn(2026, 12, 18, 10))]
    assert set(sink.shown_open()) == {2}


def test_scan_uses_an_earlier_tasks_done_date(vault):
    write_note(vault, date(2026, 12, 18), ["- [x] A <!-- task:1 --> ✅ 2026-12-18"], ldn(2026, 12, 20, 9))
    sink = ObsidianSink(ObsidianSettings(vault_path=vault), tz=LONDON)
    (c,) = sink.collect()
    assert c.completed_at == datetime(2026, 12, 18, 23, 59, 59, tzinfo=LONDON)


def test_scan_ignores_a_later_done_date(vault):
    write_note(vault, date(2026, 12, 18), ["- [x] A <!-- task:1 --> ✅ 2026-12-25"], ldn(2026, 12, 18, 9))
    (c,) = ObsidianSink(ObsidianSettings(vault_path=vault), tz=LONDON).collect()
    assert c.completed_at == ldn(2026, 12, 18, 9)


def test_scan_takes_the_earliest_tick_and_newest_note_for_open(vault):
    # a weekly task on Monday's note (ticked Tue) and Friday's (still shown open there)
    write_note(vault, date(2026, 12, 14), ["- [x] W <!-- task:5 -->", "- [ ] V <!-- task:6 -->"], ldn(2026, 12, 15, 8))
    write_note(vault, date(2026, 12, 18), ["- [ ] W <!-- task:5 -->", "- [x] V <!-- task:6 -->"], ldn(2026, 12, 18, 9))
    sink = ObsidianSink(ObsidianSettings(vault_path=vault), tz=LONDON)
    assert {c.task_id: c.completed_at for c in sink.collect()} == {5: ldn(2026, 12, 15, 8), 6: ldn(2026, 12, 18, 9)}
    assert sink.shown_open() == {}  # 5 is ticked somewhere, 6 too


def test_scan_since_skips_older_notes(vault):
    write_note(vault, date(2026, 12, 17), ["- [x] A <!-- task:1 -->"], ldn(2026, 12, 17, 10))
    write_note(vault, date(2026, 12, 18), ["- [x] B <!-- task:2 -->"], ldn(2026, 12, 18, 10))
    sink = ObsidianSink(ObsidianSettings(vault_path=vault), tz=LONDON)
    assert [c.task_id for c in sink.collect(since=ldn(2026, 12, 18))] == [2]
    assert sink.scan(since=ldn(2026, 12, 18)).notes == ("Habits/H-2026-12-18.md",)


def test_scan_ignores_other_files_and_broken_notes(vault):
    (vault / "Habits/notes.md").write_text("- [x] x <!-- task:9 -->\n")
    (vault / "Habits/H-2026-13-40.md").write_text("<!-- circadia:start -->\n- [x] x <!-- task:8 -->\n<!-- circadia:end -->\n")
    (vault / "Habits/H-2026-12-17.md").write_text("<!-- circadia:start -->\n- [x] x <!-- task:7 -->\n")
    assert ObsidianSink(ObsidianSettings(vault_path=vault), tz=LONDON).collect() == []


def test_cancelled_status_is_not_done(vault):
    write_note(vault, date(2026, 12, 18), ["- [-] A <!-- task:1 -->"], ldn(2026, 12, 18, 10))
    sink = ObsidianSink(ObsidianSettings(vault_path=vault), tz=LONDON)
    assert sink.collect() == []
    assert sink.shown_open() == {}


# --------------------------------------------------------------------------- #
# The whole loop: populate → tick in Obsidian → populate/collect
# --------------------------------------------------------------------------- #


def test_full_loop_through_obsidian(tmp_path, vault, monkeypatch):
    monkeypatch.setenv("TZ", "Europe/London")  # the sink built from settings uses the local zone
    w = World(tmp_path, sinks=("obsidian",), vault=vault)
    w.write(habit("vitamins"))
    w.write(habit("walk"))

    report = w.populate(ldn(2026, 12, 18, 9))
    assert report.ok, report.errors
    note = vault / "Habits/H-2026-12-18.md"
    ids = {t.template_id: t.id for t in report.created}

    # tick vitamins in Obsidian at 10:00
    note.write_text(note.read_text().replace(f"- [ ] Vitamins <!-- task:{ids['vitamins']} -->",
                                             f"- [x] Vitamins <!-- task:{ids['vitamins']} -->"))
    set_mtime(note, ldn(2026, 12, 18, 10))

    collected = w.collect(ldn(2026, 12, 18, 11))
    assert [t.template_id for t in collected.done] == ["vitamins"]

    # `walk` done from the CLI; the next populate ticks it in the note
    w.tasks.mark_done(ids["walk"], ldn(2026, 12, 18, 12))
    report = w.populate(ldn(2026, 12, 18, 13))
    assert report.ok, report.errors
    assert f"- [x] Walk <!-- task:{ids['walk']} -->" in note.read_text()
    assert not any("unticked" in n for n in report.collected.notices)

    # next day: both done, nothing missed, a fresh note
    report = w.populate(ldn(2026, 12, 19, 9))
    assert report.missed == ()
    assert (vault / "Habits/H-2026-12-19.md").is_file()
    w.conn.close()
