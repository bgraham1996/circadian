"""Changing habit template files on disk (the user's JSON files in `templates_dir`).

Only the field asked for changes: the file is re-read raw, so key order and every
other value stay as they were (it's re-indented with 2 spaces, as the shipped
templates are). The result is validated before it's written, and written atomically.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from app.data_models.habit import HabitTemplate, LoadResult, TemplateError


def find_template(result: LoadResult, template_id: str) -> HabitTemplate | None:
    return next((t for t in result.templates if t.id == template_id), None)


def set_active(template: HabitTemplate, active: bool) -> HabitTemplate:
    """Flip `active` in the template's file and return the template as now saved.

    The next populate stops (or starts) creating its tasks; tasks that already
    exist are left alone. Raises TemplateError if the file has gone or no longer
    validates.
    """
    path = template.source_path
    if path is None:
        raise TemplateError(["template has no file to change"], None)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise TemplateError([f"can't read it: {e}"], path) from e
    if not isinstance(raw, dict):
        raise TemplateError(["template must be a JSON object"], path)
    if raw.get("active") is active:  # already so: leave the file untouched
        return HabitTemplate.from_dict(raw, path)
    raw = _with_active(raw, active)
    saved = HabitTemplate.from_dict(raw, path)  # don't write a file that wouldn't load
    _write_atomic(path, json.dumps(raw, indent=2, ensure_ascii=False) + "\n")
    return saved


def _with_active(raw: dict, active: bool) -> dict:
    """`raw` with `active` set; a missing key goes after `name`, where the format puts it."""
    if "active" in raw:
        return {**raw, "active": active}
    out: dict = {}
    for k, v in raw.items():
        out[k] = v
        if k == "name":
            out["active"] = active
    out.setdefault("active", active)
    return out


def _write_atomic(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
