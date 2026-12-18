"""libs/config (generic) and app/settings (circadia's keys)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pytest

from app.settings import DEFAULTS_FILE, CircadiaSettings, load_settings, settings_from_dict
from app.sinks import MemorySettings, ObsidianSettings
from libs.config import ConfigError, build_section, find_config_file, read_yaml

HOME = Path.home()


# --------------------------------------------------------------------------- #
# libs/config: build_section
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Demo:
    path: Path = Path("~/demo.db")
    count: int = 3
    ratio: float = 0.5
    on: bool = False
    name: str = "x"
    tags: tuple[str, ...] = ()
    day: str = field(default="mon", metadata={"choices": ("mon", "sun")})


def build(raw):
    problems: list[str] = []
    section = build_section(Demo, raw, "demo", problems)
    return section, problems


def test_defaults_with_home_expanded():
    section, problems = build(None)
    assert problems == []
    assert section.value.path == HOME / "demo.db"
    assert section.value.count == 3
    assert section.from_file == frozenset()


def test_overrides_and_from_file():
    section, problems = build({"path": "~/other.db", "count": 7, "ratio": 2, "tags": ["a", "b"], "day": "sun"})
    assert problems == []
    v = section.value
    assert (v.path, v.count, v.ratio, v.tags, v.day) == (HOME / "other.db", 7, 2.0, ("a", "b"), "sun")
    assert section.from_file == {"path", "count", "ratio", "tags", "day"}


@pytest.mark.parametrize(
    "raw, fragment",
    [
        ({"count": "7"}, "'demo.count' must be a whole number"),
        ({"count": True}, "'demo.count' must be a whole number"),
        ({"on": "yes"}, "'demo.on' must be true or false"),
        ({"ratio": "high"}, "'demo.ratio' must be a number"),
        ({"path": ""}, "'demo.path' must be a path string"),
        ({"tags": "a"}, "'demo.tags' must be a list of strings"),
        ({"tags": ["a", 1]}, "'demo.tags' must be a list of strings"),
        ({"day": "fri"}, "'demo.day' must be one of mon, sun"),
        ({"colour": "red"}, "unknown key 'demo.colour'"),
    ],
)
def test_problems_name_the_key(raw, fragment):
    section, problems = build(raw)
    assert any(fragment in p for p in problems), problems


def test_rejected_value_falls_back_to_default():
    section, problems = build({"path": 5, "count": "x"})
    assert len(problems) == 2
    assert section.value.path == HOME / "demo.db"
    assert section.value.count == 3


def test_section_must_be_a_mapping():
    _, problems = build("nope")
    assert problems == ["'demo' must be a mapping of settings"]


# --------------------------------------------------------------------------- #
# libs/config: finding and reading the file
# --------------------------------------------------------------------------- #


def test_env_var_wins(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("")
    default = tmp_path / "default.yaml"
    default.write_text("")
    assert find_config_file("X_CONFIG", default, env={"X_CONFIG": str(f)}) == f


def test_env_var_to_missing_file_is_an_error(tmp_path):
    with pytest.raises(ConfigError, match="doesn't exist"):
        find_config_file("X_CONFIG", tmp_path / "d.yaml", env={"X_CONFIG": str(tmp_path / "missing.yaml")})


def test_default_path_used_only_if_present(tmp_path):
    default = tmp_path / "d.yaml"
    assert find_config_file("X_CONFIG", default, env={}) is None
    default.write_text("")
    assert find_config_file("X_CONFIG", default, env={"X_CONFIG": "  "}) == default


def test_read_yaml(tmp_path):
    assert read_yaml(None) == {}
    f = tmp_path / "c.yaml"
    f.write_text("a:\n  b: 1\n")
    assert read_yaml(f) == {"a": {"b": 1}}


def test_read_yaml_empty_file_is_all_defaults(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("# nothing set\n")
    assert read_yaml(f) == {}


def test_read_yaml_bad_syntax_gives_location(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("a:\n  b: [1, 2\n")
    with pytest.raises(ConfigError, match=r"not valid YAML \(line \d+, column \d+\)") as exc:
        read_yaml(f)
    assert exc.value.source == f


def test_read_yaml_top_level_must_be_a_mapping(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("- circadia\n")
    with pytest.raises(ConfigError, match="top level must be a mapping"):
        read_yaml(f)


# --------------------------------------------------------------------------- #
# app/settings: circadia's config
# --------------------------------------------------------------------------- #


def test_circadia_defaults():
    s = settings_from_dict({})
    assert s.circadia == CircadiaSettings(
        db_path=HOME / ".local/share/circadia/circadia.db",
        templates_dir=HOME / ".config/circadia/habits",
        week_starts_on="mon",
        sinks=("obsidian",),
    )
    assert s.sinks["obsidian"] == ObsidianSettings(vault_path=HOME / "Vaults/Immrama/Immrama", note_path="Habits/H-{date}.md")
    assert s.sinks["memory"] == MemorySettings()
    assert s.source is None


def test_circadia_overrides():
    s = settings_from_dict({
        "circadia": {"db_path": "/tmp/c.db", "sinks": ["memory", "obsidian"], "week_starts_on": "sun"},
        "sinks": {"obsidian": {"note_path": "Daily/Habits {date}.md"}},
    })
    assert s.circadia.db_path == Path("/tmp/c.db")
    assert s.circadia.sinks == ("memory", "obsidian")
    assert s.sinks["obsidian"].note_path == "Daily/Habits {date}.md"
    assert s.from_file == {"circadia.db_path", "circadia.sinks", "circadia.week_starts_on", "sinks.obsidian.note_path"}


def test_every_problem_reported():
    with pytest.raises(ConfigError) as exc:
        settings_from_dict({
            "circadia": {"sinks": ["obsidian", "todoist"], "week_starts_on": "monday", "day_starts_at": "04:00"},
            "sinks": {"todoist": {}, "obsidian": {"vault": "~/v"}},
            "colours": {},
            "debug": True,
        })
    found = exc.value.problems
    assert "unknown section 'colours'" in found
    assert "unknown key 'debug'" in found
    assert "unknown key 'circadia.day_starts_at'" in found
    assert "unknown key 'sinks.obsidian.vault'" in found
    assert any("unknown sink 'todoist'" in p for p in found)
    assert any("unknown sink section 'sinks.todoist'" in p for p in found)
    assert any("'circadia.week_starts_on' must be one of" in p for p in found)
    assert len(found) == 7


def test_duplicate_sink_names():
    with pytest.raises(ConfigError, match="more than once"):
        settings_from_dict({"circadia": {"sinks": ["memory", "memory"]}})


def test_no_sinks_is_allowed():
    assert settings_from_dict({"circadia": {"sinks": []}}).circadia.sinks == ()


def test_load_settings_from_env_file(tmp_path):
    f = tmp_path / "circadia.yaml"
    f.write_text("circadia:\n  templates_dir: ~/habits\nsinks:\n  memory:\n")
    s = load_settings(env={"CIRCADIA_CONFIG": str(f)})
    assert s.source == f
    assert s.circadia.templates_dir == HOME / "habits"


def test_load_settings_names_the_file_on_error(tmp_path):
    f = tmp_path / "circadia.yaml"
    f.write_text("circadia:\n  sinks: obsidian\n")
    with pytest.raises(ConfigError) as exc:
        load_settings(env={"CIRCADIA_CONFIG": str(f)})
    assert exc.value.source == f
    assert str(f) in str(exc.value)


def test_explain_marks_where_each_value_came_from():
    s = settings_from_dict({"circadia": {"week_starts_on": "sun"}})
    rows = {key: (value, origin) for key, value, origin in s.explain()}
    assert rows["circadia.week_starts_on"] == ("sun", "file")
    assert rows["circadia.db_path"] == (str(HOME / ".local/share/circadia/circadia.db"), "default")
    assert rows["circadia.sinks"] == (["obsidian"], "default")
    assert rows["sinks.obsidian.note_path"] == ("Habits/H-{date}.md", "default")


# --------------------------------------------------------------------------- #
# The shipped defaults file
# --------------------------------------------------------------------------- #


def test_defaults_file_matches_the_code_defaults():
    """app/config.default.yaml must show exactly the defaults, and every key."""
    data = read_yaml(DEFAULTS_FILE)
    shipped = settings_from_dict(data, source=DEFAULTS_FILE)
    defaults = settings_from_dict({})
    assert shipped.circadia == defaults.circadia
    assert dict(shipped.sinks) == dict(defaults.sinks)
    every_key = {key for key, _, _ in defaults.explain()}
    assert shipped.from_file == every_key, "config.default.yaml is missing a key"


def test_yaml_tilde_alone_is_null_not_home():
    """`db_path: ~` is YAML null; it must be rejected, not silently become a default."""
    with pytest.raises(ConfigError, match="'circadia.db_path' must be a path string"):
        settings_from_dict({"circadia": {"db_path": None}})
