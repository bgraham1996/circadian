"""The Textual TUI (app/tui.py), driven headlessly with Textual's pilot on a temp db and vault.

Time is a FakeClock, so tests move it explicitly and call `sync()` instead of
waiting on intervals.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from textual.content import Content
from textual.widgets import OptionList, Static

from app.data_models.habit import HabitTemplate, TaskStatus
from app.populate import populate
from app.settings import settings_from_dict
from app.storage import TaskRepository, open_db
from app.tui import CircadiaApp, TemplatesScreen, history_dots, read_snapshot
from libs.config import ConfigError

LONDON = ZoneInfo("Europe/London")
SAT = datetime(2026, 12, 19, 9, 0, tzinfo=LONDON)  # weekly guitar (mon/wed/fri) is past; piano (sat) is today


def plain(markup) -> str:
    """What a user actually sees (tags applied, escapes removed)."""
    return Content.from_markup(str(markup)).plain


def habit(id, period="day", on=(), points=1, streak_length=0, streak_bonus=0, name=None):
    return {"version": 1, "id": id, "name": name or id.replace("-", " ").title(), "active": True,
            "schedule": {"period": period, "on": list(on), "create_at": "00:30"},
            "scoring": {"points": points, "streak_length": streak_length, "streak_bonus": streak_bonus}}


class FakeClock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kw) -> None:
        self.now += timedelta(**kw)


class RecordingApp(CircadiaApp):
    """CircadiaApp that records notifications instead of showing toasts."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.notes: list[tuple[str, str]] = []

    def notify(self, message, *, severity="information", **kw) -> None:
        self.notes.append((severity, plain(message)))


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TZ", "Europe/London")
    templates = tmp_path / "templates"
    templates.mkdir()
    for data in (habit("vitamins"), habit("meditate", name="Meditate"),
                 habit("piano", period="week", on=["tue", "thu", "sat"], name="Practice piano")):
        (templates / f"{data['id']}.json").write_text(json.dumps(data))
    vault = tmp_path / "vault"
    (vault / ".obsidian").mkdir(parents=True)
    (vault / "Habits").mkdir()
    settings = settings_from_dict({
        "circadia": {"db_path": str(tmp_path / "c.db"), "templates_dir": str(templates)},
        "sinks": {"obsidian": {"vault_path": str(vault)}},
    })
    conn = open_db(settings.circadia.db_path)

    class Env:
        pass

    e = Env()
    e.settings, e.conn, e.vault, e.templates, e.clock = settings, conn, vault, templates, FakeClock(SAT)
    e.tasks = lambda: TaskRepository(conn).list()
    yield e
    conn.close()


def drive(app: CircadiaApp, scenario) -> None:
    async def runner() -> None:
        async with app.run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            await scenario(app, pilot)

    asyncio.run(runner())


def make(env, **kw) -> RecordingApp:
    return RecordingApp(env.settings, env.conn, LONDON, clock=env.clock, **kw)


def text(app, wid: str) -> str:
    return plain(app.query_one(f"#{wid}", Static).render())


def today_task(env, template_id):
    return next(t for t in env.tasks() if t.template_id == template_id and t.created_for == SAT.date())


def first_week(env):
    """Populate from Tuesday, so piano has its Tue and Thu tasks by Saturday."""
    populate(env.settings, env.conn, now=datetime(2026, 12, 15, 9, tzinfo=LONDON), sinks=[], tz=LONDON)
    populate(env.settings, env.conn, now=SAT, sinks=[], tz=LONDON)


# --------------------------------------------------------------------------- #
# pure pieces
# --------------------------------------------------------------------------- #

def test_history_dots_pad_to_width():
    assert plain(history_dots(("done", "missed", "open"), width=5)) == "  ●○◐"


def test_snapshot_groups_weekly_tasks_into_one_row(env):
    first_week(env)
    piano_template = HabitTemplate.from_file(env.templates / "piano.json")
    snap = read_snapshot(env.conn, SAT, LONDON, templates={"piano": piano_template})
    assert [r.label for r in snap.daily] == ["Meditate", "Vitamins"]
    (piano,) = snap.longer
    assert [t.created_for.isoformat() for t in piano.tasks] == ["2026-12-15", "2026-12-17", "2026-12-19"]
    assert (piano.done, piano.needed, piano.complete) == (0, 3, False)


# --------------------------------------------------------------------------- #
# the app
# --------------------------------------------------------------------------- #

def test_empty_db_says_how_to_start(env):
    async def scenario(app, pilot):
        assert "No tasks yet" in text(app, "today")
        assert "press p to populate" in text(app, "today")
        assert not app.query_one("#longer").display
        assert "no history yet" in text(app, "habits")

    drive(make(env), scenario)


def test_populate_key_creates_tasks_and_writes_the_note(env):
    async def scenario(app, pilot):
        await pilot.press("p")
        await pilot.pause()
        assert any(m.startswith("populate: created 5") for _, m in app.notes), app.notes  # piano Tue/Thu too
        assert "Meditate" in text(app, "today") and "Vitamins" in text(app, "today")
        assert app.query_one("#longer").display
        assert "Practice piano" in text(app, "longer")
        assert (env.vault / "Habits/H-2026-12-19.md").is_file()

    drive(make(env), scenario)


def test_space_ticks_the_selected_task_through_the_completion_path(env):
    first_week(env)

    async def scenario(app, pilot):
        assert app.selected == "meditate/2026-12-19"
        assert "▌" in text(app, "today").splitlines()[0]
        await pilot.press("space")
        await pilot.pause()
        meditate = today_task(env, "meditate")
        assert (meditate.status, meditate.completed_via) == (TaskStatus.DONE, "tui")
        assert ("information", "✓ Meditate  +1") in app.notes
        assert "09:00 tui" in text(app, "today")
        assert app.query_one("#today").border_subtitle == "1/2 done · +1"
        # the cursor stays on the row it was on
        assert app.selected == "meditate/2026-12-19"

    drive(make(env), scenario)


def test_u_unticks_and_space_on_a_complete_row_toggles_back(env):
    first_week(env)

    async def scenario(app, pilot):
        await pilot.press("space")
        await pilot.pause()
        await pilot.press("u")
        await pilot.pause()
        meditate = today_task(env, "meditate")
        assert meditate.status is TaskStatus.OPEN and meditate.completed_via is None
        assert ("information", "Meditate is open again") in app.notes
        await pilot.press("space", "space")  # tick, then untick
        await pilot.pause()
        assert today_task(env, "meditate").status is TaskStatus.OPEN

    drive(make(env), scenario)


def test_weekly_row_ticks_its_oldest_open_task_first(env):
    first_week(env)

    async def scenario(app, pilot):
        await pilot.press("j", "j")  # meditate → vitamins → piano
        await pilot.pause()
        assert app.selected.startswith("piano/")
        await pilot.press("space")
        await pilot.pause()
        piano = sorted((t for t in env.tasks() if t.template_id == "piano"), key=lambda t: t.instance)
        assert [t.status for t in piano] == [TaskStatus.DONE, TaskStatus.OPEN, TaskStatus.OPEN]
        row = text(app, "longer")
        assert "✓○○" in row and "1/3" in row
        assert app.query_one("#longer").border_title == "this week"

    drive(make(env), scenario)


def test_undo_of_an_obsidian_tick_warns_to_untick_the_note(env):
    first_week(env)
    repo = TaskRepository(env.conn)
    vit = today_task(env, "vitamins")
    repo.set_sink_ref(vit.id, "obsidian", "ref")
    repo.mark_done(vit.id, SAT, 0, via="obsidian")

    async def scenario(app, pilot):
        await pilot.press("j")
        await pilot.press("u")
        await pilot.pause()
        assert any(sev == "warning" and "untick it in obsidian too" in m for sev, m in app.notes), app.notes

    drive(make(env), scenario)


def test_changes_from_another_shell_show_up_on_sync(env):
    first_week(env)

    async def scenario(app, pilot):
        vit = today_task(env, "vitamins")
        TaskRepository(env.conn).mark_done(vit.id, SAT, 0, via="cli")
        app.sync()
        await pilot.pause()
        assert "09:00 cli" in text(app, "today")

    drive(make(env), scenario)


def test_all_daily_done_turns_the_view_complete(env):
    first_week(env)

    async def scenario(app, pilot):
        await pilot.press("space", "j", "space")
        await pilot.pause()
        assert app.query_one("#main").has_class("complete")
        assert "2 of 2 done today" in plain(app.query_one("#topstate", Static).render())

    drive(make(env), scenario)


def test_ticking_after_expiry_is_refused(env):
    first_week(env)
    app = make(env)

    async def scenario(app, pilot):
        env.clock.now = datetime(2026, 12, 20, 0, 45, tzinfo=LONDON)  # Saturday's tasks have expired
        await pilot.press("space")
        await pilot.pause()

    drive(app, scenario)
    assert all(t.status is not TaskStatus.DONE for t in env.tasks())


def test_templates_screen_lists_templates_and_closes(env):
    async def scenario(app, pilot):
        await pilot.press("t")
        await pilot.pause()
        assert isinstance(app.screen, TemplatesScreen)
        options = app.screen.query_one("#template-list", OptionList)
        rows = [plain(options.get_option_at_index(i).prompt) for i in range(options.option_count)]
        assert any("Practice piano" in r and "week: tue, thu, sat" in r for r in rows), rows
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, TemplatesScreen)

    drive(make(env), scenario)


def test_runs_panel_toggles_and_lists_runs(env):
    first_week(env)

    async def scenario(app, pilot):
        assert not app.query_one("#runs").display
        await pilot.press("r")
        await pilot.pause()
        assert app.query_one("#runs").display
        assert "populate" in text(app, "runs") and "created" in text(app, "runs")

    drive(make(env), scenario)


def test_collect_key_reports(env):
    async def scenario(app, pilot):
        await pilot.press("c")
        await pilot.pause()
        assert any("collect: 0 tasks ticked" in m for _, m in app.notes), app.notes

    drive(make(env), scenario)


def test_terminal_theme_from_config(env):
    s = settings_from_dict({"circadia": {"db_path": str(env.settings.circadia.db_path)},
                            "ui": {"theme": "terminal"}})

    async def scenario(app, pilot):
        assert app.theme == "circadia-terminal"
        assert app.native_ansi_color

    drive(RecordingApp(s, env.conn, LONDON, clock=env.clock), scenario)


def test_bad_theme_is_a_config_error():
    with pytest.raises(ConfigError, match="ui.theme"):
        settings_from_dict({"ui": {"theme": "neon"}})


# --------------------------------------------------------------------------- #
# help, and switching templates on and off
# --------------------------------------------------------------------------- #

def test_question_mark_opens_help_and_esc_closes_it(env):
    from app.tui import HelpScreen

    async def scenario(app, pilot):
        await pilot.press("question_mark")
        await pilot.pause()
        assert isinstance(app.screen, HelpScreen)
        shown = plain(app.screen.query_one("#help-text", Static).render())
        assert "tick the selected habit" in shown and "skipped" in shown
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, HelpScreen)

    drive(make(env), scenario)


def test_space_in_templates_switches_a_template_off_and_on(env):
    path = env.templates / "piano.json"
    keys_before = list(json.loads(path.read_text()))

    async def scenario(app, pilot):
        await pilot.press("t")
        await pilot.pause()
        options = app.screen.query_one("#template-list", OptionList)
        i = next(i for i in range(options.option_count) if options.get_option_at_index(i).id == "piano")
        options.highlighted = i
        await pilot.press("space")
        await pilot.pause()
        assert json.loads(path.read_text())["active"] is False
        assert list(json.loads(path.read_text())) == keys_before  # only the value changed
        assert "○ off" in plain(options.get_option_at_index(i).prompt)
        assert any("Practice piano is off" in m for _, m in app.notes), app.notes
        await pilot.press("space")
        await pilot.pause()
        assert json.loads(path.read_text())["active"] is True
        assert "● on" in plain(options.get_option_at_index(i).prompt)

    drive(make(env), scenario)


def test_a_template_switched_off_gets_no_new_tasks(env):
    from app.template_files import set_active

    set_active(HabitTemplate.from_file(env.templates / "piano.json"), False)
    populate(env.settings, env.conn, now=SAT, sinks=[], tz=LONDON)
    assert {t.template_id for t in env.tasks()} == {"meditate", "vitamins"}


def test_activity_panel_shows_the_heatmap_and_toggles(env):
    first_week(env)

    async def scenario(app, pilot):
        await pilot.press("space")  # meditate done: today 1 of 2
        await pilot.pause()
        shown = text(app, "activity")
        assert "Mon" in shown and "■" in shown and "score" in shown
        assert "1/13 done" in shown and "of 5" in shown  # Tue–Sat: 2 dailies a day + 3 piano
        await pilot.press("a")
        await pilot.pause()
        assert not app.query_one("#activity").display

    drive(make(env), scenario)


def test_backgrounds_are_clear(env):
    async def scenario(app, pilot):
        assert app.screen.styles.background.ansi == -1  # ansi_default: the terminal's own background
        assert app.native_ansi_color  # else Textual converts ansi_default to a fixed colour

    drive(make(env), scenario)
