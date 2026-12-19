"""The `circadia` CLI, end to end with click's CliRunner on a temp config, db and vault."""

from __future__ import annotations

import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from click.testing import CliRunner

from app.cli import cli
from app.data_models.habit import TaskStatus
from app.storage import TaskRepository, open_db

LONDON = ZoneInfo("Europe/London")
AT = "2026-12-18T09:00"


def habit(id, period="day", on=(), points=1, active=True, streak_length=0, streak_bonus=0):
    return {"version": 1, "id": id, "name": id.replace("-", " ").title(), "active": active,
            "schedule": {"period": period, "on": list(on), "create_at": "00:30"},
            "scoring": {"points": points, "streak_length": streak_length, "streak_bonus": streak_bonus}}


class Setup:
    def __init__(self, tmp_path):
        self.root = tmp_path
        self.templates = tmp_path / "templates"
        self.templates.mkdir()
        self.vault = tmp_path / "vault"
        (self.vault / ".obsidian").mkdir(parents=True)
        (self.vault / "Habits").mkdir()
        self.db = tmp_path / "data" / "circadia.db"
        self.config = tmp_path / "config.yaml"
        self.config.write_text(
            f"circadia:\n  db_path: {self.db}\n  templates_dir: {self.templates}\n"
            f"sinks:\n  obsidian:\n    vault_path: {self.vault}\n"
        )
        self.runner = CliRunner()

    def write(self, data, name=None):
        (self.templates / f"{name or data['id']}.json").write_text(json.dumps(data))

    def run(self, *args):
        return self.runner.invoke(cli, ["--config", str(self.config), *args], catch_exceptions=False)

    def tasks(self):
        conn = open_db(self.db)
        try:
            return TaskRepository(conn).list()
        finally:
            conn.close()


@pytest.fixture
def s(tmp_path, monkeypatch):
    monkeypatch.setenv("TZ", "Europe/London")
    monkeypatch.delenv("CIRCADIA_CONFIG", raising=False)
    setup = Setup(tmp_path)
    setup.write(habit("vitamins"))
    setup.write(habit("weekly-review", period="week", on=["mon"], points=3))
    yield setup
    os.environ.pop("CIRCADIA_CONFIG", None)


def test_help():
    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    for cmd in ("populate", "collect", "today", "done", "undo", "score", "templates", "config", "tui"):
        assert cmd in result.output


def test_populate_then_today(s):
    result = s.run("populate", "--at", AT)
    assert result.exit_code == 0, result.output
    assert "created 2 task(s)" in result.output
    assert (s.vault / "Habits/H-2026-12-18.md").is_file()

    result = s.run("today", "--at", AT)
    assert result.exit_code == 0
    assert "Today — Fri 18 Dec" in result.output
    assert "Vitamins" in result.output
    assert "Longer periods" in result.output and "Weekly Review" in result.output
    assert "this week, from Mon 14 Dec" in result.output


def test_no_subcommand_means_today(s):
    s.run("populate", "--at", AT)
    result = s.run()
    assert result.exit_code == 0
    assert "Today" in result.output


def test_populate_dry_run_writes_nothing(s):
    result = s.run("populate", "--dry-run", "--at", AT)
    assert result.exit_code == 0
    assert "would create 2 task(s)" in result.output
    assert "obsidian would write Habits/H-2026-12-18.md" in result.output
    assert list((s.vault / "Habits").iterdir()) == []


def test_done_and_undo(s):
    s.run("populate", "--at", AT)
    vit = next(t for t in s.tasks() if t.template_id == "vitamins")

    result = s.run("done", str(vit.id), "--at", "2026-12-18T10:00")
    assert result.exit_code == 0, result.output
    assert "✓ Vitamins (2026-12-18): +1" in result.output
    assert "next populate ticks it in obsidian" in result.output
    done = next(t for t in s.tasks() if t.id == vit.id)
    assert (done.status, done.completed_via) == (TaskStatus.DONE, "cli")

    assert "already done" in s.run("done", str(vit.id)).output

    # the next populate writes it ticked in the note
    s.run("populate", "--at", "2026-12-18T11:00")
    assert f"- [x] Vitamins <!-- task:{vit.id} -->" in (s.vault / "Habits/H-2026-12-18.md").read_text()

    result = s.run("undo", str(vit.id))
    assert result.exit_code == 0
    assert "untick it there too" in result.output
    undone = next(t for t in s.tasks() if t.id == vit.id)
    assert undone.status is not TaskStatus.DONE and undone.completed_via is None


def test_done_after_expiry_is_refused(s):
    s.run("populate", "--at", AT)
    vit = next(t for t in s.tasks() if t.template_id == "vitamins")
    result = s.run("done", str(vit.id), "--at", "2026-12-19T09:00")
    assert result.exit_code == 1
    assert "after it expired" in result.output


def test_done_unknown_task(s):
    result = s.run("done", "999")
    assert result.exit_code == 1
    assert "No task 999" in result.output


def test_undo_open_task(s):
    s.run("populate", "--at", AT)
    vit = next(t for t in s.tasks() if t.template_id == "vitamins")
    result = s.run("undo", str(vit.id))
    assert result.exit_code == 1
    assert "nothing to undo" in result.output


def test_tick_in_obsidian_then_collect(s):
    s.run("populate", "--at", AT)
    vit = next(t for t in s.tasks() if t.template_id == "vitamins")
    note = s.vault / "Habits/H-2026-12-18.md"
    note.write_text(note.read_text().replace(f"- [ ] Vitamins <!-- task:{vit.id} -->", f"- [x] Vitamins <!-- task:{vit.id} -->"))
    ts = datetime(2026, 12, 18, 10, tzinfo=LONDON).timestamp()
    os.utime(note, (ts, ts))
    result = s.run("collect", "--at", "2026-12-18T11:00")
    assert result.exit_code == 0, result.output
    assert "collect marked 1 task(s) done" in result.output
    assert next(t for t in s.tasks() if t.id == vit.id).completed_via == "obsidian"


def test_score(s):
    s.run("populate", "--at", AT)
    vit = next(t for t in s.tasks() if t.template_id == "vitamins")
    s.run("done", str(vit.id), "--at", "2026-12-18T10:00")
    result = s.run("score")
    assert result.exit_code == 0
    assert "Score 1" in result.output
    assert "Vitamins" in result.output and "100% (1/1)" in result.output


def test_templates_list_and_all(s):
    s.write(habit("paused", active=False))
    result = s.run("templates")
    assert result.exit_code == 0
    assert "vitamins" in result.output and "weekly-review" in result.output
    assert "paused" not in result.output
    assert "week: mon at 00:30" in result.output
    result = s.run("templates", "--all")
    assert "paused" in result.output


def test_templates_check(s):
    result = s.run("templates", "check")
    assert result.exit_code == 0
    assert "2 ok, 0 with problems" in result.output
    (s.templates / "broken.json").write_text('{"version": 1, "id": "Bad Id"}')
    result = s.run("templates", "check")
    assert result.exit_code == 1
    assert "bad broken.json" in result.output
    assert "'id' must be lowercase-with-dashes" in result.output
    # a bad template also shows up (and fails) in the plain listing
    assert s.run("templates").exit_code == 1


def test_config(s):
    result = s.run("config")
    assert result.exit_code == 0
    assert f"Config file: {s.config}" in result.output
    assert "circadia.week_starts_on" in result.output and "default" in result.output
    assert "sink obsidian: ok" in result.output


def test_bad_config_exits_2(s):
    s.config.write_text("circadia:\n  sinks: obsidian\n  colour: red\n")
    result = s.run("config")
    assert result.exit_code == 2
    assert "Config error" in result.output
    assert "unknown key 'circadia.colour'" in result.output


def test_bad_at_value(s):
    result = s.run("populate", "--at", "tomorrow")
    assert result.exit_code == 2
    assert "isn't a date-time" in result.output


def test_today_with_no_tasks(s):
    result = s.run("today")
    assert result.exit_code == 0
    assert "No tasks yet" in result.output


def test_populate_reports_errors_with_exit_1(s):
    (s.templates / "broken.json").write_text("{ nope")
    result = s.run("populate", "--at", AT)
    assert result.exit_code == 1
    assert "not valid JSON" in result.output


def test_templates_enable_disable(s):
    result = s.run("templates", "disable", "vitamins")
    assert result.exit_code == 0, result.output
    assert "Vitamins is now inactive" in result.output
    assert json.loads((s.templates / "vitamins.json").read_text())["active"] is False
    assert "already inactive" in s.run("templates", "disable", "vitamins").output
    assert "vitamins" not in s.run("templates").output
    result = s.run("templates", "enable", "vitamins")
    assert "Vitamins is now active" in result.output
    assert json.loads((s.templates / "vitamins.json").read_text())["active"] is True


def test_templates_enable_unknown(s):
    result = s.run("templates", "enable", "nope")
    assert result.exit_code == 1
    assert "No template 'nope'" in result.output
