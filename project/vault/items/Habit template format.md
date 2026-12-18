---
FileType: 🚥 Dev Item
Type: Tech-Debt
Status: Done
Priority: 🔴
Bucket: data
Cycle: "1"
DependsOn: 
StartDate: 2026-12-18
EndDate: 2026-12-18
tags: [data, schema, templates]
---
# Summary
`app/habit_templates/base_habit.json` is the first sketch of a habit template, but it isn't valid JSON: keys are unquoted, booleans are strings (`"True"`), and the nesting is uneven. Every other part of circadia reads templates, so settle the format first.

# Development Plan
- [x] Rewrite `base_habit.json` as valid JSON. Proposed shape:
  ```json
  {
    "version": 1,
    "id": "take-vitamins",
    "name": "Take vitamins",
    "active": true,
    "tags": [],
    "project_codes": [],
    "schedule": {
      "create_at": "00:30",
      "period": "day",
      "on": []
    },
    "scoring": {
      "mode": "binary",
      "target_minutes": 0,
      "points": 1,
      "streak_length": 7,
      "streak_bonus": 3
    }
  }
  ```
  - `create_at` (was `toplevel.time`): when the task is created.
  - `period` (`day | week | month | quarter | year`) plus `on` replace the four `*wise.on` flags and `repeats`.
  - `on` lists the dates tasks are created on: weekdays for `week` (`["mon", "thu"]`), day numbers for `month` (`[1, 15]`, `-1` = last day), `MM-DD` for `year`, and month-of-quarter + day for `quarter` (`["m1-15", "m3-01"]`). **One task per entry**, so "twice a quarter" is two entries. Empty `on` = one task at the start of the period (every day for `day`).
  - The first draft's `times_per_period` is gone: the count is `len(on)`, so the two can never disagree.
  - `mode` is `binary` or `timer`, replacing the two string booleans; `length` becomes `target_minutes`. For now a timer habit is completed by a tick like any other; `target_minutes` is only shown on the task (e.g. "Read (30 min)").
  - `active` decides whether populate uses the template.
  - `version` lets the format change later.
- [x] Write the format down in [[habit-template-format]] (vault `docs/`).
- [x] A test that every shipped template parses and validates (`tests/test_habit_model.py`).

# Progress
- **2026-12-18:** built on branch `cycle-1/habit-templates`. `base_habit.json` is now the proposed shape (a daily binary habit). Format doc written. Beyond the proposal: only `version`, `id`, `name`, `schedule.period` are required, the rest have defaults; unknown keys are errors; `id` must be lowercase-with-dashes; `target_minutes` must be 0 for binary habits. Still open: how dates missing from a period (31st, Feb 29) resolve, for the schedule engine.
- Merged into `master` 2026-12-18.

# Decisions
- **Templates aren't live** (Ben, 2026-12-17). Tasks copy what they need at creation time.
- **N per period = tasks on set dates, independent of each other** (Ben, 2026-12-17). The second quarterly task appears on its date whether or not the first was done.
- **Ticking is enough for timer habits for now** (Ben, 2026-12-17). Recording minutes can come later.

# Dependencies
##### Depends on
- Nothing. This can start now.
##### Requires
- Nothing extra

# Links
##### Relevant Docs
- [[roadmap]]
- [[Cycle 1]]
##### Prerequisite for
- [[Habit template model]]
- [[Template management]]
