"""Scoring and streaks: periods, streaks, bonuses, score, rates — and through collect."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.collect import collect
from app.data_models.habit import HabitTemplate, Task, TaskStatus
from app.populate import populate
from app.scoring import Scorer, best_streak, current_streak, periods, status_at
from app.settings import settings_from_dict
from app.sinks import MemorySink
from app.storage import EntryKind, ScoreRepository, TaskRepository, open_db

LONDON = ZoneInfo("Europe/London")


def ldn(y, m, d, hh=9, mm=0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=LONDON)


def tpl(id="walk", period="day", on=(), points=1, streak_length=0, streak_bonus=0):
    return HabitTemplate.from_dict({
        "version": 1, "id": id, "name": id.title(), "schedule": {"period": period, "on": list(on)},
        "scoring": {"points": points, "streak_length": streak_length, "streak_bonus": streak_bonus},
    })


@pytest.fixture
def conn():
    c = open_db()
    yield c
    c.close()


class Days:
    """Make daily tasks for a template directly in the db and set their outcomes."""

    def __init__(self, conn, template):
        self.repo = TaskRepository(conn)
        self.template = template

    def add(self, day: date, outcome: str = "open", at_hour: int = 12) -> Task:
        t = Task.from_template(self.template, day.isoformat(), 0, created_for=day,
                               expires_at=datetime.combine(day + timedelta(days=1), datetime.min.time(), tzinfo=LONDON))
        stored, _ = self.repo.create_if_absent(t, ldn(day.year, day.month, day.day, 0))
        if outcome == "done":
            return self.repo.mark_done(stored.id, ldn(day.year, day.month, day.day, at_hour))
        if outcome == "missed":
            return self.repo.mark_missed(stored.id)
        return stored

    def run(self, start: date, outcomes: str) -> None:
        """outcomes: one char per day — d(one), m(issed), o(pen)."""
        for i, ch in enumerate(outcomes):
            self.add(start + timedelta(days=i), {"d": "done", "m": "missed", "o": "open"}[ch])


D0 = date(2026, 12, 1)


# --------------------------------------------------------------------------- #
# status_at and periods
# --------------------------------------------------------------------------- #


def test_status_at(conn):
    days = Days(conn, tpl())
    t = days.add(D0, "done", at_hour=15)
    assert status_at(t, ldn(2026, 12, 1, 14)) is TaskStatus.OPEN
    assert status_at(t, ldn(2026, 12, 1, 15)) is TaskStatus.DONE
    open_task = days.add(D0 + timedelta(days=1))
    assert status_at(open_task, ldn(2026, 12, 2, 23)) is TaskStatus.OPEN
    assert status_at(open_task, ldn(2026, 12, 3, 0)) is TaskStatus.MISSED  # expired, even if not yet marked


def test_multi_instance_period_status(conn):
    repo = TaskRepository(conn)
    q = tpl("review", period="quarter", on=["m1-15", "m3-01"])
    exp = ldn(2027, 1, 1, 0, 30)
    a, _ = repo.create_if_absent(Task.from_template(q, "2026-Q4", 0, created_for=date(2026, 10, 15), expires_at=exp), ldn(2026, 10, 15))
    b, _ = repo.create_if_absent(Task.from_template(q, "2026-Q4", 1, created_for=date(2026, 12, 1), expires_at=exp), ldn(2026, 12, 1))
    repo.mark_done(a.id, ldn(2026, 10, 20))
    tasks = repo.list(template_id="review")
    assert [p.status for p in periods(tasks, ldn(2026, 12, 10), LONDON)] == ["open"]
    repo.mark_done(b.id, ldn(2026, 12, 11))
    tasks = repo.list(template_id="review")
    assert [p.status for p in periods(tasks, ldn(2026, 12, 12), LONDON)] == ["done"]
    assert [p.status for p in periods(tasks, ldn(2027, 1, 2), LONDON)] == ["done"]


# --------------------------------------------------------------------------- #
# Streaks
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "outcomes, current, best",
    [
        ("", 0, 0),
        ("ddd", 3, 3),
        ("dddo", 3, 3),  # today's still open: doesn't break it
        ("dddmo", 0, 3),  # a miss resets to 0 (and today, still open, starts nothing yet)
        ("ddmdd", 2, 2),
        ("dddddmdd", 2, 5),
        ("mmm", 0, 0),
        ("o", 0, 0),
    ],
)
def test_streaks(conn, outcomes, current, best):
    # as of the last day's evening: a task counts as missed once it has expired, which is
    # also when populate marks it, so "m" days are followed by at least one more day here
    Days(conn, tpl()).run(D0, outcomes)
    as_of = ldn(2026, 12, len(outcomes) or 1, 18)  # evening of the last day
    s = Scorer(conn, LONDON)
    assert s.streak("walk", as_of) == current
    assert s.best_streak("walk", as_of) == best


def test_streak_as_of_the_past(conn):
    Days(conn, tpl()).run(D0, "dddm")
    s = Scorer(conn, LONDON)
    assert s.streak("walk", ldn(2026, 12, 3, 18)) == 3
    assert s.streak("walk", ldn(2026, 12, 2, 18)) == 2
    assert s.streak("walk", ldn(2026, 12, 4, 18)) == 3  # the 4th could still be done that evening
    assert s.streak("walk", ldn(2026, 12, 5, 1)) == 0  # once it expired, it was missed


def test_an_open_task_past_expiry_counts_as_missed(conn):
    Days(conn, tpl()).run(D0, "ddo")  # the 3rd was never marked, and it's now the 5th
    assert Scorer(conn, LONDON).streak("walk", ldn(2026, 12, 5)) == 0


def test_gaps_without_tasks_dont_break_a_streak(conn):
    days = Days(conn, tpl())
    days.add(D0, "done")
    days.add(D0 + timedelta(days=5), "done")  # paused in between
    assert Scorer(conn, LONDON).streak("walk", ldn(2026, 12, 6, 18)) == 2


def test_skipped_period_is_passed_over(conn):
    days = Days(conn, tpl())
    days.add(D0, "done")
    s = days.add(D0 + timedelta(days=1))
    conn.execute("UPDATE tasks SET status = 'skipped' WHERE id = ?", (s.id,))
    conn.commit()
    days.add(D0 + timedelta(days=2), "done")
    assert Scorer(conn, LONDON).streak("walk", ldn(2026, 12, 3, 18)) == 2


def test_pure_streak_helpers_ignore_skipped():
    from app.scoring import PeriodResult
    ps = [PeriodResult(str(i), D0 + timedelta(days=i), st, ()) for i, st in enumerate(["done", "skipped", "done", "open"])]
    assert current_streak(ps) == 2
    assert best_streak(ps) == 2


# --------------------------------------------------------------------------- #
# Bonus
# --------------------------------------------------------------------------- #


def test_bonus_on_every_nth_period(conn):
    t = tpl(streak_length=3, streak_bonus=5)
    days = Days(conn, t)
    s = Scorer(conn, LONDON)
    bonuses = []
    for i in range(7):
        task = days.add(D0 + timedelta(days=i))
        at = ldn(2026, 12, 1 + i, 12)
        bonus = s.bonus_for_completion(task, at)
        TaskRepository(conn).mark_done(task.id, at, bonus)
        bonuses.append(bonus)
    assert bonuses == [0, 0, 5, 0, 0, 5, 0]


def test_bonus_restarts_after_a_miss(conn):
    t = tpl(streak_length=2, streak_bonus=4)
    days = Days(conn, t)
    days.run(D0, "dm")
    s = Scorer(conn, LONDON)
    third = days.add(D0 + timedelta(days=2))
    assert s.bonus_for_completion(third, ldn(2026, 12, 3, 12)) == 0  # streak is 1
    TaskRepository(conn).mark_done(third.id, ldn(2026, 12, 3, 12))
    fourth = days.add(D0 + timedelta(days=3))
    assert s.bonus_for_completion(fourth, ldn(2026, 12, 4, 12)) == 4


def test_no_bonus_without_rules(conn):
    days = Days(conn, tpl())
    days.run(D0, "dd")
    third = days.add(D0 + timedelta(days=2))
    assert Scorer(conn, LONDON).bonus_for_completion(third, ldn(2026, 12, 3, 12)) == 0


def test_bonus_only_when_the_period_completes(conn):
    repo = TaskRepository(conn)
    q = tpl("review", period="week", on=["mon", "thu"], streak_length=1, streak_bonus=10)
    exp = ldn(2026, 12, 21, 0, 0)
    mon, _ = repo.create_if_absent(Task.from_template(q, "2026-W51", 0, created_for=date(2026, 12, 14), expires_at=exp), ldn(2026, 12, 14))
    thu, _ = repo.create_if_absent(Task.from_template(q, "2026-W51", 1, created_for=date(2026, 12, 17), expires_at=exp), ldn(2026, 12, 17))
    s = Scorer(conn, LONDON)
    assert s.bonus_for_completion(mon, ldn(2026, 12, 14, 12)) == 0  # thursday still open
    repo.mark_done(mon.id, ldn(2026, 12, 14, 12))
    assert s.bonus_for_completion(thu, ldn(2026, 12, 17, 12)) == 10


def test_bonus_uses_the_tasks_snapshot_not_the_template(conn):
    days = Days(conn, tpl(streak_length=1, streak_bonus=2))
    task = days.add(D0)
    # the template is later edited to a bigger bonus; this task keeps its own rules
    assert Scorer(conn, LONDON).bonus_for_completion(task, ldn(2026, 12, 1, 12)) == 2


# --------------------------------------------------------------------------- #
# Score and rates
# --------------------------------------------------------------------------- #


def test_score(conn):
    days = Days(conn, tpl(points=2))
    days.run(D0, "ddm")
    TaskRepository(conn).conn.execute("UPDATE tasks SET bonus_awarded = 3 WHERE created_for = '2026-12-02'")
    conn.commit()
    scores = ScoreRepository(conn)
    scores.add_entry(EntryKind.USED, -4, ldn(2026, 12, 3, 10), "a treat")
    s = Scorer(conn, LONDON).score(ldn(2026, 12, 4))
    assert (s.points, s.bonus, s.entries, s.total) == (4, 3, -4, 3)


def test_score_as_of_the_past(conn):
    Days(conn, tpl(points=2)).run(D0, "ddd")
    s = Scorer(conn, LONDON)
    assert s.score(ldn(2026, 12, 2, 13)).total == 4
    assert s.score(ldn(2026, 12, 1, 11)).total == 0


def test_template_edit_leaves_past_scores_alone(conn):
    t = tpl(points=1)
    days = Days(conn, t)
    days.run(D0, "dd")
    days.template = replace(t, scoring=replace(t.scoring, points=10))
    days.add(D0 + timedelta(days=2), "done")
    assert Scorer(conn, LONDON).score(ldn(2026, 12, 4)).points == 12


def test_completion_rate(conn):
    Days(conn, tpl()).run(D0, "ddmdo")
    s = Scorer(conn, LONDON)
    assert s.completion_rate("walk") == 0.75  # the open one doesn't count
    assert s.completion_rate("walk", since=date(2026, 12, 3)) == 0.5
    assert s.completion_rate("walk", until=date(2026, 12, 2)) == 1.0
    assert s.completion_rate("nope") is None


def test_habits_overview(conn):
    Days(conn, tpl("walk")).run(D0, "ddd")
    Days(conn, tpl("read")).run(D0, "dmd")
    stats = Scorer(conn, LONDON).habits(ldn(2026, 12, 3, 18))
    assert [(h.template_id, h.current_streak, h.best_streak, h.done, h.missed) for h in stats] == [
        ("read", 1, 1, 2, 1), ("walk", 3, 3, 3, 0),
    ]


def test_naive_as_of_rejected(conn):
    with pytest.raises(ValueError, match="timezone-aware"):
        Scorer(conn, LONDON).score(datetime(2026, 12, 1))


# --------------------------------------------------------------------------- #
# Through populate + collect
# --------------------------------------------------------------------------- #


def test_collect_awards_and_stores_the_bonus(tmp_path):
    d = tmp_path / "templates"
    d.mkdir()
    (d / "walk.json").write_text(json.dumps(tpl(streak_length=2, streak_bonus=5).to_dict()))
    settings = settings_from_dict({"circadia": {"templates_dir": str(d), "sinks": ["memory"]}})
    conn = open_db()
    sink = MemorySink()
    repo = TaskRepository(conn)
    for day in (1, 2):
        (t,) = populate(settings, conn, now=ldn(2026, 12, day, 9), tz=LONDON, sinks=[sink]).created
        sink.tick(t.id, ldn(2026, 12, day, 10))
        collect(settings, conn, now=ldn(2026, 12, day, 11), sinks=[sink], tz=LONDON)
    assert [t.bonus_awarded for t in repo.list()] == [0, 5]
    assert Scorer(conn, LONDON).score(ldn(2026, 12, 2, 12)).total == 2 + 5
    conn.close()
