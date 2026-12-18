"""The Obsidian lib (blocks, checklists, safe writes) and the Obsidian sink on a temp vault."""

from __future__ import annotations

import json
import os
from dataclasses import replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.data_models.habit import HabitTemplate, Task, TaskStatus
from app.populate import populate
from app.settings import settings_from_dict
from app.sinks import ObsidianSettings, ObsidianSink, SinkError
from app.sinks.obsidian import END, START, render_block, render_line
from app.storage import TaskRepository, open_db
from libs.apis.obsidian import (
    BlockError,
    ChecklistItem,
    Vault,
    VaultError,
    parse_checklist,
    read_block,
    replace_block,
    write_note,
)

LONDON = ZoneInfo("Europe/London")
DAY = date(2026, 12, 18)  # a Friday


def tpl(id, name, period="day", on=(), mode="binary", target=0):
    return HabitTemplate.from_dict({
        "version": 1, "id": id, "name": name, "schedule": {"period": period, "on": list(on)},
        "scoring": {"mode": mode, "target_minutes": target},
    })


def task(id, template, period_key=DAY.isoformat(), created_for=DAY, status=TaskStatus.OPEN):
    t = Task.from_template(template, period_key, 0, created_for=created_for,
                           expires_at=datetime(2026, 12, 19, 0, 30, tzinfo=LONDON))
    return replace(t, id=id, status=status)


VITAMINS = tpl("vitamins", "Take vitamins")
READ = tpl("read", "Read", mode="timer", target=30)
REVIEW = tpl("review", "Quarterly review", period="quarter", on=["m1-15", "m3-01"])


@pytest.fixture
def vault(tmp_path):
    (tmp_path / ".obsidian").mkdir()
    (tmp_path / "Habits").mkdir()
    return tmp_path


@pytest.fixture
def sink(vault):
    return ObsidianSink(ObsidianSettings(vault_path=vault))


def note(vault, day=DAY):
    return (vault / f"Habits/H-{day.isoformat()}.md").read_text()


# --------------------------------------------------------------------------- #
# libs/apis/obsidian
# --------------------------------------------------------------------------- #


def test_read_and_replace_block():
    text = f"# Title\n\nintro\n{START}\nold line\n{END}\noutro\n"
    assert read_block(text, START, END) == "old line\n"
    assert replace_block(text, "new 1\nnew 2", START, END) == f"# Title\n\nintro\n{START}\nnew 1\nnew 2\n{END}\noutro\n"


def test_replace_block_appends_when_absent():
    assert replace_block("# Note\n", "a\n", START, END) == f"# Note\n\n{START}\na\n{END}\n"
    assert replace_block("", "a\n", START, END) == f"{START}\na\n{END}\n"


def test_empty_block():
    text = f"{START}\n{END}\n"
    assert read_block(text, START, END) == ""
    assert replace_block(text, "x\n", START, END) == f"{START}\nx\n{END}\n"


@pytest.mark.parametrize(
    "text",
    [f"{START}\nno end\n", f"{END}\n{START}\n", f"{START}\n{END}\n{START}\n{END}\n", f"{END}\n"],
)
def test_malformed_markers(text):
    with pytest.raises(BlockError):
        read_block(text, START, END)


def test_marker_must_be_its_own_line():
    text = f"talking about {START} inline\n"
    assert read_block(text, START, END) is None


def test_parse_checklist():
    items = parse_checklist("- [ ] a <!-- task:1 -->\n  - [x] b\n* [-] c\nplain\n")
    assert [i.status if isinstance(i, ChecklistItem) else i for i in items] == [" ", "x", "-", "plain"]
    assert items[0].text == "a <!-- task:1 -->"
    assert items[1].checked and items[1].indent == "  "
    assert not items[2].checked


def test_vault_resolve_refuses_escape(tmp_path):
    v = Vault(tmp_path)
    assert v.resolve("Habits/x.md") == (tmp_path / "Habits/x.md").resolve()
    with pytest.raises(VaultError):
        v.resolve("../outside.md")
    with pytest.raises(VaultError):
        v.resolve("/etc/passwd")
    (tmp_path / "link").symlink_to(tmp_path.parent)
    with pytest.raises(VaultError):
        v.resolve("link/escaped.md")


def test_write_note_is_atomic_and_skips_unchanged(tmp_path):
    p = tmp_path / "n.md"
    assert write_note(p, "hello\n")
    os.utime(p, (1_000_000, 1_000_000))
    assert not write_note(p, "hello\n")
    assert p.stat().st_mtime == 1_000_000  # unchanged note keeps its mtime
    assert write_note(p, "bye\n")
    assert p.read_text() == "bye\n"
    assert [x.name for x in tmp_path.iterdir()] == ["n.md"]  # no temp files left


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #


def test_render_line():
    assert render_line(task(142, VITAMINS)) == "- [ ] Take vitamins <!-- task:142 -->"
    assert render_line(task(143, READ)) == "- [ ] Read (30 min) <!-- task:143 -->"
    assert render_line(task(118, REVIEW, "2026-Q4", date(2026, 12, 1))) == \
        "- [ ] Quarterly review (this quarter, from Tue 1 Dec) <!-- task:118 -->"
    assert render_line(task(5, VITAMINS, status=TaskStatus.DONE)).startswith("- [x] ")
    assert render_line(replace(task(1, VITAMINS), id=None)).endswith("<!-- task:new -->")


def test_block_orders_daily_first():
    body = render_block([task(118, REVIEW, "2026-Q4", date(2026, 12, 1)), task(143, READ), task(142, VITAMINS)], None)
    assert [line.split(" <!--")[0] for line in body.splitlines()] == [
        "- [ ] Read (30 min)", "- [ ] Take vitamins", "- [ ] Quarterly review (this quarter, from Tue 1 Dec)",
    ]


# --------------------------------------------------------------------------- #
# The sink
# --------------------------------------------------------------------------- #


def test_send_creates_the_note(sink, vault):
    refs = sink.send(DAY, [task(142, VITAMINS), task(143, READ)])
    assert refs == {142: "Habits/H-2026-12-18.md", 143: "Habits/H-2026-12-18.md"}
    assert note(vault) == (
        "---\ntype: habits\ndate: 2026-12-18\ncreated_by: circadia\n---\n"
        "# Habits — Fri 18 Dec\n\n"
        f"{START}\n"
        "- [ ] Read (30 min) <!-- task:143 -->\n"
        "- [ ] Take vitamins <!-- task:142 -->\n"
        f"{END}\n"
    )


def test_resend_is_idempotent(sink, vault):
    tasks = [task(142, VITAMINS), task(143, READ)]
    sink.send(DAY, tasks)
    first = note(vault)
    path = vault / "Habits/H-2026-12-18.md"
    os.utime(path, (1_000_000, 1_000_000))
    sink.send(DAY, tasks)
    assert note(vault) == first
    assert path.stat().st_mtime == 1_000_000  # not rewritten


def test_new_tasks_are_added_without_duplicates(sink, vault):
    sink.send(DAY, [task(142, VITAMINS)])
    sink.send(DAY, [task(142, VITAMINS), task(143, READ)])
    body = read_block(note(vault), START, END)
    assert body.count("task:142") == 1 and body.count("task:143") == 1


def test_text_around_the_block_is_untouched(sink, vault):
    sink.send(DAY, [task(142, VITAMINS)])
    path = vault / "Habits/H-2026-12-18.md"
    text = path.read_text().replace("created_by: circadia\n", "created_by: circadia\nmood: good\n")
    text = text.replace(f"{START}\n", f"Slept badly.\n\n{START}\n") + "\n## Notes\nWalked to work.\n"
    path.write_text(text)
    sink.send(DAY, [task(142, VITAMINS), task(143, READ)])
    after = path.read_text()
    assert "mood: good" in after
    assert "Slept badly.\n\n" + START in after
    assert after.endswith("\n## Notes\nWalked to work.\n")
    assert "task:143" in after


def test_ticks_are_kept_verbatim(sink, vault):
    sink.send(DAY, [task(142, VITAMINS), task(143, READ)])
    path = vault / "Habits/H-2026-12-18.md"
    # the user ticks in Obsidian; the Tasks plugin appends a done date
    ticked = "- [x] Take vitamins <!-- task:142 --> ✅ 2026-12-18"
    path.write_text(path.read_text().replace("- [ ] Take vitamins <!-- task:142 -->", ticked))
    sink.send(DAY, [task(142, VITAMINS), task(143, READ)])  # db still says open: not collected yet
    assert ticked in note(vault)


def test_done_elsewhere_is_written_ticked(sink, vault):
    sink.send(DAY, [task(142, VITAMINS)])
    sink.send(DAY, [task(142, VITAMINS, status=TaskStatus.DONE)])
    assert "- [x] Take vitamins <!-- task:142 -->" in note(vault)


def test_unticked_done_task_is_ticked_again(sink, vault):
    sink.send(DAY, [task(142, VITAMINS, status=TaskStatus.DONE)])
    path = vault / "Habits/H-2026-12-18.md"
    path.write_text(path.read_text().replace("- [x]", "- [ ]"))
    sink.send(DAY, [task(142, VITAMINS, status=TaskStatus.DONE)])
    assert "- [x] Take vitamins <!-- task:142 -->" in note(vault)


def test_tasks_no_longer_sent(sink, vault):
    sink.send(DAY, [task(142, VITAMINS), task(118, REVIEW, "2026-Q4", date(2026, 12, 1))])
    path = vault / "Habits/H-2026-12-18.md"
    path.write_text(path.read_text().replace("- [ ] Take vitamins", "- [x] Take vitamins"))
    sink.send(DAY, [])  # e.g. both expired
    body = read_block(note(vault), START, END)
    assert "task:142" in body  # ticked: kept until collect reads it
    assert "task:118" not in body  # unticked: dropped


def test_hand_written_lines_in_the_block_are_kept(sink, vault):
    sink.send(DAY, [task(142, VITAMINS)])
    path = vault / "Habits/H-2026-12-18.md"
    path.write_text(path.read_text().replace(f"{END}", f"- [ ] stretch (my own)\n{END}"))
    sink.send(DAY, [task(142, VITAMINS), task(143, READ)])
    body = read_block(note(vault), START, END)
    assert body.splitlines()[-1] == "- [ ] stretch (my own)"


def test_no_tasks_and_no_note_writes_nothing(sink, vault):
    assert sink.send(DAY, []) == {}
    assert list((vault / "Habits").iterdir()) == []


def test_existing_note_without_block_gets_one_appended(sink, vault):
    path = vault / "Habits/H-2026-12-18.md"
    path.write_text("# My own habits note\n")
    sink.send(DAY, [task(142, VITAMINS)])
    assert note(vault) == f"# My own habits note\n\n{START}\n- [ ] Take vitamins <!-- task:142 -->\n{END}\n"


def test_broken_markers_are_not_guessed(sink, vault):
    path = vault / "Habits/H-2026-12-18.md"
    path.write_text(f"{START}\n- [ ] x\n")
    with pytest.raises(SinkError, match="fix the circadia markers"):
        sink.send(DAY, [task(142, VITAMINS)])
    assert path.read_text() == f"{START}\n- [ ] x\n"


def test_send_refuses_a_bad_setup(tmp_path):
    with pytest.raises(SinkError, match="isn't a folder"):
        ObsidianSink(ObsidianSettings(vault_path=tmp_path / "nope")).send(DAY, [task(1, VITAMINS)])


def test_send_requires_ids(sink):
    with pytest.raises(SinkError, match="no id"):
        sink.send(DAY, [replace(task(1, VITAMINS), id=None)])


def test_preview_writes_nothing(sink, vault):
    ref, text = sink.preview(DAY, [replace(task(1, VITAMINS), id=None)])
    assert ref == "Habits/H-2026-12-18.md"
    assert "- [ ] Take vitamins <!-- task:new -->" in text
    assert list((vault / "Habits").iterdir()) == []


# --------------------------------------------------------------------------- #
# Through populate
# --------------------------------------------------------------------------- #


def test_populate_writes_todays_note(vault, tmp_path):
    habits = tmp_path / "templates"  # not "habits": macOS paths ignore case, and the vault has Habits/
    habits.mkdir()
    (habits / "vitamins.json").write_text(json.dumps(VITAMINS.to_dict()))
    settings = settings_from_dict({
        "circadia": {"templates_dir": str(habits), "sinks": ["obsidian"]},
        "sinks": {"obsidian": {"vault_path": str(vault)}},
    })
    conn = open_db()
    now = datetime(2026, 12, 18, 9, tzinfo=LONDON)

    dry = populate(settings, conn, now=now, tz=LONDON, dry_run=True)
    assert dry.previews["obsidian"][0] == "Habits/H-2026-12-18.md"
    assert any("would write Habits/H-2026-12-18.md" in line for line in dry.summary())
    assert list((vault / "Habits").iterdir()) == []

    report = populate(settings, conn, now=now, tz=LONDON)
    assert report.ok, report.errors
    (t,) = TaskRepository(conn).list()
    assert t.sink == "obsidian" and t.sink_ref == "Habits/H-2026-12-18.md"
    assert f"- [ ] Take vitamins <!-- task:{t.id} -->" in note(vault)

    # tomorrow: a new note; yesterday's is left as it was
    populate(settings, conn, now=now + timedelta(days=1), tz=LONDON)
    assert "task:" in note(vault, date(2026, 12, 19))
    assert f"task:{t.id}" in note(vault)
