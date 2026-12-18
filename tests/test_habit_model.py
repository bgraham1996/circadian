"""Habit template format + model: parsing, validation, loading and task snapshots."""

from __future__ import annotations

import copy
import json
from dataclasses import replace
from datetime import date, datetime, time
from pathlib import Path

import pytest

from app.data_models.habit import (
    HabitTemplate,
    Period,
    ScoringMode,
    Task,
    TaskStatus,
    TemplateError,
    load_templates,
)

SHIPPED = Path(__file__).resolve().parents[1] / "app" / "habit_templates"

VALID = {
    "version": 1,
    "id": "read",
    "name": "Read",
    "active": True,
    "tags": ["mind"],
    "project_codes": ["CIRC001"],
    "schedule": {"create_at": "06:15", "period": "week", "on": ["mon", "thu"]},
    "scoring": {"mode": "timer", "target_minutes": 30, "points": 2, "streak_length": 4, "streak_bonus": 5},
}


def with_(**changes):
    """A copy of VALID with dotted-path overrides, e.g. with_(**{"schedule.on": []})."""
    data = copy.deepcopy(VALID)
    for path, value in changes.items():
        *parents, key = path.split(".")
        node = data
        for part in parents:
            node = node[part]
        node[key] = value
    return data


def problems(data) -> list[str]:
    with pytest.raises(TemplateError) as exc:
        HabitTemplate.from_dict(data)
    return exc.value.problems


# --------------------------------------------------------------------------- #
# Shipped templates
# --------------------------------------------------------------------------- #


def test_every_shipped_template_parses_and_validates():
    paths = sorted(SHIPPED.glob("*.json"))
    assert paths, "no shipped templates found"
    for path in paths:
        HabitTemplate.from_file(path)


def test_base_habit_is_a_daily_binary_habit():
    t = HabitTemplate.from_file(SHIPPED / "base_habit.json")
    assert t.schedule.period is Period.DAY
    assert t.schedule.create_at == time(0, 30)
    assert t.schedule.on == ()
    assert t.scoring.mode is ScoringMode.BINARY


# --------------------------------------------------------------------------- #
# Parsing and round-trip
# --------------------------------------------------------------------------- #


def test_parses_full_template():
    t = HabitTemplate.from_dict(VALID)
    assert t.id == "read"
    assert t.schedule.period is Period.WEEK
    assert t.schedule.on == ("mon", "thu")
    assert t.scoring.target_minutes == 30
    assert t.tags == ("mind",)


def test_round_trip():
    assert HabitTemplate.from_dict(VALID).to_dict() == VALID


def test_minimal_template_gets_defaults():
    t = HabitTemplate.from_dict({"version": 1, "id": "walk", "name": "Walk", "schedule": {"period": "day"}})
    assert t.active is True
    assert t.schedule.create_at == time(0, 0)
    assert t.scoring.mode is ScoringMode.BINARY
    assert t.scoring.points == 1
    assert t.scoring.streak_length == 0


def test_weekdays_are_normalised_to_lowercase():
    t = HabitTemplate.from_dict(with_(**{"schedule.on": ["Mon", "FRI"]}))
    assert t.schedule.on == ("mon", "fri")


@pytest.mark.parametrize(
    "period, on",
    [
        ("month", [1, 15, -1]),
        ("quarter", ["m1-15", "m3-01"]),
        ("year", ["01-01", "02-29", "12-31"]),
        ("day", []),
    ],
)
def test_valid_on_entries_per_period(period, on):
    t = HabitTemplate.from_dict(with_(**{"schedule.period": period, "schedule.on": on}))
    assert list(t.schedule.on) == on


# --------------------------------------------------------------------------- #
# Validation errors
# --------------------------------------------------------------------------- #


def test_unknown_keys_are_rejected_at_every_level():
    data = with_(colour="red", **{"schedule.every": 2, "scoring.multiplier": 3})
    found = problems(data)
    assert "unknown key 'colour'" in found
    assert "unknown key 'schedule.every'" in found
    assert "unknown key 'scoring.multiplier'" in found


def test_missing_required_keys():
    found = problems({"schedule": {}})
    for key in ("version", "id", "name"):
        assert f"missing required key '{key}'" in found
    assert "missing required key 'schedule.period'" in found


def test_all_problems_reported_together():
    data = with_(id="Bad Id", active="yes", **{"scoring.points": -1})
    assert len(problems(data)) == 3


@pytest.mark.parametrize(
    "changes, fragment",
    [
        ({"version": 2}, "'version' must be 1"),
        ({"version": True}, "'version' must be 1"),
        ({"id": "Take Vitamins"}, "'id' must be lowercase-with-dashes"),
        ({"name": "  "}, "'name' must be a non-empty string"),
        ({"active": "True"}, "'active' must be true or false"),
        ({"tags": "mind"}, "'tags' must be a list of strings"),
        ({"schedule.create_at": "25:00"}, "'schedule.create_at' must be 24h"),
        ({"schedule.create_at": "6:15"}, "'schedule.create_at' must be 24h"),
        ({"schedule.period": "fortnight"}, "'schedule.period' must be one of"),
        ({"schedule.on": "mon"}, "'schedule.on' must be a list"),
        ({"scoring.mode": "count"}, "'scoring.mode' must be binary | timer"),
        ({"scoring.points": 1.5}, "'scoring.points' must be a whole number"),
        ({"scoring.streak_bonus": True}, "'scoring.streak_bonus' must be a whole number"),
    ],
)
def test_bad_values(changes, fragment):
    assert any(fragment in p for p in problems(with_(**changes)))


def test_timer_mode_needs_a_target():
    assert any("timer habits need" in p for p in problems(with_(**{"scoring.target_minutes": 0})))


def test_binary_mode_cannot_have_a_target():
    data = with_(**{"scoring.mode": "binary"})  # VALID's target is 30
    assert any("only for timer habits" in p for p in problems(data))


@pytest.mark.parametrize(
    "period, entry",
    [
        ("day", "mon"),
        ("week", "monday"),
        ("week", 1),
        ("month", 0),
        ("month", 32),
        ("month", -2),
        ("month", "15"),
        ("month", True),
        ("quarter", "m4-01"),
        ("quarter", "m1-32"),
        ("quarter", "01-15"),
        ("year", "02-30"),
        ("year", "13-01"),
        ("year", "3-21"),
    ],
)
def test_on_entries_that_dont_fit_the_period(period, entry):
    data = with_(**{"schedule.period": period, "schedule.on": [entry]})
    assert any(f"doesn't fit period '{period}'" in p for p in problems(data))


def test_duplicate_on_dates_rejected():
    data = with_(**{"schedule.on": ["mon", "Mon"]})
    assert any("more than once" in p for p in problems(data))


def test_non_object_template():
    assert problems([1, 2]) == ["template must be a JSON object"]


# --------------------------------------------------------------------------- #
# Loading a folder
# --------------------------------------------------------------------------- #


def write(dir: Path, name: str, content) -> Path:
    path = dir / name
    path.write_text(content if isinstance(content, str) else json.dumps(content))
    return path


def test_load_templates_skips_bad_files(tmp_path):
    write(tmp_path, "a.json", VALID)
    bad_json = write(tmp_path, "b.json", "{ id: 'x' }")
    invalid = write(tmp_path, "c.json", with_(id="other", **{"schedule.period": "fortnight"}))
    write(tmp_path, "notes.txt", "ignored")

    result = load_templates(tmp_path)
    assert [t.id for t in result.templates] == ["read"]
    assert [e.source for e in result.errors] == [bad_json, invalid]
    assert "not valid JSON" in str(result.errors[0])
    assert result.templates[0].source_path == tmp_path / "a.json"


def test_load_templates_rejects_duplicate_ids(tmp_path):
    write(tmp_path, "a.json", VALID)
    dup = write(tmp_path, "b.json", with_(name="Read again"))
    result = load_templates(tmp_path)
    assert len(result.templates) == 1
    assert result.errors[0].source == dup
    assert "already used by a.json" in str(result.errors[0])


def test_active_filter(tmp_path):
    write(tmp_path, "a.json", VALID)
    write(tmp_path, "b.json", with_(id="paused", active=False))
    result = load_templates(tmp_path)
    assert len(result.templates) == 2
    assert [t.id for t in result.active] == ["read"]


def test_load_empty_or_missing_dir(tmp_path):
    assert load_templates(tmp_path).templates == ()
    assert load_templates(tmp_path / "nope").templates == ()


# --------------------------------------------------------------------------- #
# Tasks
# --------------------------------------------------------------------------- #


def make_task(template: HabitTemplate) -> Task:
    return Task.from_template(
        template,
        "2026-W51",
        1,
        created_for=date(2026, 12, 17),
        expires_at=datetime(2026, 12, 21, 0, 30),
    )


def test_task_from_template():
    task = make_task(HabitTemplate.from_dict(VALID))
    assert task.template_id == "read"
    assert task.period_key == "2026-W51"
    assert task.instance == 1
    assert task.status is TaskStatus.OPEN
    assert task.points == 2
    assert task.label == "Read (30 min)"
    assert task.id is None


def test_binary_task_label_is_just_the_name():
    t = HabitTemplate.from_file(SHIPPED / "base_habit.json")
    assert make_task(t).label == "Take vitamins"


def test_task_snapshot_is_independent_of_later_template_edits():
    template = HabitTemplate.from_dict(VALID)
    task = make_task(template)
    edited = replace(template, name="Read fiction", scoring=replace(template.scoring, points=10))
    assert task.name == "Read"
    assert task.points == 2
    assert make_task(edited).points == 10
