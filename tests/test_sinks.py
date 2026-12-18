"""The sink interface, registry, memory sink and the Obsidian sink's health check."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime

import pytest

from app.data_models.habit import HabitTemplate, Task
from app.sinks import (
    Completion,
    MemorySink,
    ObsidianSettings,
    ObsidianSink,
    Sink,
    SinkError,
    SinkSpec,
    UnknownSinkError,
    build_sinks,
    get_spec,
    register,
    registered,
)
from app.settings import settings_from_dict

DAY = date(2026, 12, 18)
TEMPLATE = HabitTemplate.from_dict({"version": 1, "id": "walk", "name": "Walk", "schedule": {"period": "day"}})


def task(task_id: int | None, name: str = "Walk") -> Task:
    t = Task.from_template(
        replace(TEMPLATE, name=name), DAY.isoformat(), 0,
        created_for=DAY, expires_at=datetime(2026, 12, 19, 0, 0),
    )
    return replace(t, id=task_id)


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #


def test_builtins_are_registered():
    assert {"memory", "obsidian"} <= set(registered())


def test_build_sinks_from_settings_in_order():
    s = settings_from_dict({
        "circadia": {"sinks": ["obsidian", "memory"]},
        "sinks": {"obsidian": {"note_path": "H/{date}.md"}},
    })
    sinks = build_sinks(s.circadia.sinks, s.sinks)
    assert [x.name for x in sinks] == ["obsidian", "memory"]
    assert sinks[0].settings.note_path == "H/{date}.md"
    assert all(isinstance(x, Sink) for x in sinks)


def test_build_sinks_uses_defaults_without_settings():
    (sink,) = build_sinks(["obsidian"], {})
    assert sink.settings == ObsidianSettings()


def test_unknown_sink():
    with pytest.raises(UnknownSinkError, match="unknown sink 'todoist'"):
        build_sinks(["todoist"], {})
    with pytest.raises(UnknownSinkError):
        get_spec("todoist")


def test_register_rejects_a_clashing_name():
    @dataclass(frozen=True)
    class Other:
        pass

    with pytest.raises(ValueError, match="already registered"):
        register(SinkSpec("memory", Other, MemorySink))
    register(get_spec("memory"))  # re-registering the same spec is fine


# --------------------------------------------------------------------------- #
# Memory sink
# --------------------------------------------------------------------------- #


def test_memory_round_trip():
    sink = MemorySink()
    refs = sink.send(DAY, [task(1), task(2, "Read")])
    assert refs == {1: "memory:2026-12-18:1", 2: "memory:2026-12-18:2"}
    assert sink.collect() == []

    at = datetime(2026, 12, 18, 9, 0)
    sink.tick(2, at, minutes=25)
    assert sink.collect() == [Completion(2, at, 25)]


def test_memory_send_is_idempotent():
    sink = MemorySink()
    sink.send(DAY, [task(1)])
    sink.send(DAY, [task(1), task(2)])
    assert sorted(sink.sent[DAY]) == [1, 2]


def test_memory_collect_since():
    sink = MemorySink()
    sink.send(DAY, [task(1), task(2)])
    sink.tick(1, datetime(2026, 12, 18, 8, 0))
    sink.tick(2, datetime(2026, 12, 18, 20, 0))
    assert [c.task_id for c in sink.collect(since=datetime(2026, 12, 18, 12, 0))] == [2]
    sink.untick(2)
    assert [c.task_id for c in sink.collect()] == [1]


def test_send_requires_stored_tasks():
    with pytest.raises(SinkError, match="no id"):
        MemorySink().send(DAY, [task(None)])


def test_cannot_tick_a_task_never_sent():
    with pytest.raises(SinkError):
        MemorySink().tick(9, datetime(2026, 12, 18, 9, 0))


# --------------------------------------------------------------------------- #
# Obsidian sink: settings and check (send/collect come with their own items)
# --------------------------------------------------------------------------- #


def vault(tmp_path, folders=("Habits",)):
    (tmp_path / ".obsidian").mkdir()
    for f in folders:
        (tmp_path / f).mkdir()
    return tmp_path


def test_obsidian_note_path(tmp_path):
    sink = ObsidianSink(ObsidianSettings(vault_path=tmp_path))
    assert sink.note_for(DAY) == tmp_path / "Habits/H-2026-12-18.md"


def test_obsidian_check_healthy(tmp_path):
    assert ObsidianSink(ObsidianSettings(vault_path=vault(tmp_path))).check() == []


@pytest.mark.parametrize(
    "note_path, fragment",
    [
        ("Habits/today.md", "must contain {date}"),
        ("/abs/{date}.md", "must be relative"),
        ("../{date}.md", "must be relative"),
        ("Habits/{date}.txt", "must end in .md"),
        ("Habits/{date}-{n}.md", "only use the {date} placeholder"),
        ("Missing/{date}.md", "doesn't exist yet"),
    ],
)
def test_obsidian_check_note_path_problems(tmp_path, note_path, fragment):
    sink = ObsidianSink(ObsidianSettings(vault_path=vault(tmp_path), note_path=note_path))
    assert any(fragment in p for p in sink.check()), sink.check()


def test_obsidian_check_vault_problems(tmp_path):
    missing = ObsidianSink(ObsidianSettings(vault_path=tmp_path / "nope")).check()
    assert any("isn't a folder" in p for p in missing)
    not_a_vault = ObsidianSink(ObsidianSettings(vault_path=tmp_path)).check()
    assert any("isn't a vault" in p for p in not_a_vault)


def test_obsidian_send_and_collect_not_built_yet(tmp_path):
    sink = ObsidianSink(ObsidianSettings(vault_path=tmp_path))
    with pytest.raises(NotImplementedError):
        sink.send(DAY, [task(1)])
    with pytest.raises(NotImplementedError):
        sink.collect()
