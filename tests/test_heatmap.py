"""app/heatmap.py: per-day counts, colours and the grid."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from textual.content import Content

from app.data_models.habit import Scoring, Task, TaskStatus
from app.heatmap import (
    CYAN, DARK, PINK, Day, calendar, cell, cell_colour, daily, heatmap_lines, hex_colour, mix, summarise,
)

D = date(2026, 12, 16)  # a Wednesday


def task(day, status=TaskStatus.OPEN, points=1, bonus=0, tid="x", instance=0):
    return Task(template_id=tid, name=tid, period_key=day.isoformat(), instance=instance, created_for=day,
                expires_at=datetime(2027, 1, 1, tzinfo=UTC), scoring=Scoring(points=points), status=status,
                bonus_awarded=bonus)


def plain(markup: str) -> str:
    return Content.from_markup(markup).plain


def test_daily_counts_tasks_dated_that_day_and_ignores_skipped():
    days = daily([task(D, TaskStatus.DONE, points=2, bonus=3), task(D, tid="y"),
                  task(D, TaskStatus.SKIPPED, tid="z"), task(D - timedelta(days=1), TaskStatus.MISSED)])
    assert days[D] == Day(tasks=2, done=1, score=5)
    assert days[D - timedelta(days=1)] == Day(1, 0, 0)


def test_brightness_is_relative_to_that_days_own_task_count():
    # 1 of 1 done and 4 of 4 done are equally bright, whatever the other days hold
    assert cell_colour(Day(1, 1, 4), best=4) == cell_colour(Day(4, 4, 4), best=4) == hex_colour(CYAN)
    half = cell_colour(Day(4, 2, 4), best=4)
    assert half != hex_colour(CYAN) and half == hex_colour(mix(DARK, CYAN, 0.3 + 0.7 * 0.5))


def test_colour_runs_pink_to_cyan_by_score_against_the_best_day():
    assert cell_colour(Day(2, 2, 0), best=10) == hex_colour(PINK)
    assert cell_colour(Day(2, 2, 10), best=10) == hex_colour(CYAN)
    assert cell_colour(Day(2, 2, 5), best=10) == hex_colour(mix(PINK, CYAN, 0.5))


def test_cells_for_empty_and_undone_days():
    assert cell(None, 5) == " "
    assert cell(Day(0, 0, 0), 5) == " "
    assert plain(cell(Day(3, 0, 0), 5)) == "·"
    assert plain(cell(Day(3, 1, 1), 5)) == "■"


def test_calendar_ends_with_the_week_holding_the_day():
    grid = calendar(D, 2)
    assert grid[0] == [date(2026, 12, 7), date(2026, 12, 14)]  # Mondays
    assert grid[2][1] == D and grid[3][1] is None  # Thursday hasn't happened
    assert calendar(D, 1, "sun")[0] == [date(2026, 12, 13)]


def test_heatmap_lines_label_rows_and_mark_today():
    lines = heatmap_lines({D: Day(2, 2, 2)}, D, 2, today=D)
    assert len(lines) == 8 and plain(lines[1]).startswith("Mon")
    assert "[u]" in lines[3]  # Wednesday's row carries today's cell


def test_summarise():
    days = {D: Day(2, 2, 5), D - timedelta(days=1): Day(3, 1, 1), D - timedelta(days=40): Day(1, 1, 9)}
    s = summarise(days, D - timedelta(days=7), D)
    assert (s.days, s.perfect, s.done, s.tasks, s.best_day, s.best_score) == (2, 1, 3, 5, D, 5)
