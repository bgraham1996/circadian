---
FileType: 🚥 Dev Item
Type: Feature
Status: In Progress
Priority: 🟡
Bucket: core
Cycle: "2"
DependsOn: "[[Habit template format]], [[CLI v1]]"
StartDate: 2026-12-18
EndDate: 
tags: [core, templates]
---
> [!info] 2026-12-18: `circadia templates enable|disable ID` built (on branch `cycle-2/tui`, with the TUI's on/off toggle): `app/template_files.set_active` rewrites only `active`, validates first, writes atomically. Tests in `tests/test_template_files.py` and `test_cli.py`.

# Summary
Make templates easy to create and change without hand-editing JSON: new from the base, enable/disable, validate, and a few presets. Because tasks snapshot their points, changing a template is always safe for history.

# Development Plan
- [ ] `circadia templates new NAME [--period quarter --times 2] [--at 00:30] [--points 3]` writes a file from `base_habit.json`.
- [x] `circadia templates enable | disable ID` flips `active` (the next run stops creating tasks; existing open tasks stay).
- [ ] `circadia templates edit ID` opens the file in `$EDITOR` and validates on save.
- [ ] Presets shipped in `app/habit_templates/` (daily binary, weekday timer, monthly, twice a quarter).
- [ ] `circadia templates show ID` lists its recent tasks, noting which template versions (`template_hash`) produced them.
- [ ] Tests: new → valid file, enable/disable effect on the next populate, preset validation.

# Notes from cycle 1 (2026-12-18)
- Cycle 1 already built `circadia templates [--all]` (schedule, next due, current streak) and `circadia templates check`; `Task.template_hash` is stored, ready for `templates show`.

# Dependencies
##### Depends on
- [[Habit template format]]
- [[CLI v1]]
##### Requires
- Nothing extra

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
- [[Pause and retire templates]]
