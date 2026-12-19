"""app/template_files.py: changing `active` in a template file and nothing else."""

from __future__ import annotations

import json

import pytest

from app.data_models.habit import HabitTemplate, TemplateError
from app.template_files import set_active

BASE = {"version": 1, "id": "piano", "name": "Practice piano", "active": True, "tags": ["music"],
        "schedule": {"period": "week", "on": ["tue", "thu", "sat"], "create_at": "00:30"}}


def write(tmp_path, data):
    path = tmp_path / "piano.json"
    path.write_text(json.dumps(data, indent=2) + "\n")
    return path


def test_set_active_changes_only_that_value(tmp_path):
    path = write(tmp_path, BASE)
    saved = set_active(HabitTemplate.from_file(path), False)
    assert saved.active is False
    assert json.loads(path.read_text()) == {**BASE, "active": False}
    assert list(json.loads(path.read_text())) == list(BASE)
    assert not list(tmp_path.glob(".*.tmp"))  # no temp file left behind


def test_missing_active_key_is_added_after_name(tmp_path):
    data = {k: v for k, v in BASE.items() if k != "active"}
    path = write(tmp_path, data)
    set_active(HabitTemplate.from_file(path), False)
    assert list(json.loads(path.read_text()))[:4] == ["version", "id", "name", "active"]


def test_already_so_leaves_the_file_untouched(tmp_path):
    path = write(tmp_path, BASE)
    before = path.stat().st_mtime_ns
    assert set_active(HabitTemplate.from_file(path), True).active is True
    assert path.stat().st_mtime_ns == before


def test_a_file_broken_since_loading_is_not_written(tmp_path):
    path = write(tmp_path, BASE)
    template = HabitTemplate.from_file(path)
    path.write_text(json.dumps({**BASE, "id": "Bad Id"}))
    with pytest.raises(TemplateError, match="lowercase"):
        set_active(template, False)
    assert json.loads(path.read_text())["active"] is True
