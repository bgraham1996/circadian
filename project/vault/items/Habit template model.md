---
FileType: 🚥 Dev Item
Type: Feature
Status: Planned
Priority: 🔴
Bucket: core
Cycle: "1"
DependsOn: "[[Habit template format]]"
StartDate: 
EndDate: 
tags: [core, model]
---
# Summary
Fill in the empty `app/data_models/habit.py`: typed, validated Python objects for a **template** and the **task** it produces. Templates are read from the templates folder; tasks are what populate stores and sends to sinks.

# Development Plan
- [ ] Frozen dataclasses (stdlib):
  - `HabitTemplate` (`id`, `name`, `active`, `tags`, `project_codes`, `schedule`, `scoring`, `source_path`)
  - `Schedule` (`create_at`, `period`, `on`)
  - `Scoring` (`mode`, `target_minutes`, `points`, `streak_length`, `streak_bonus`)
  - `Task` (`id`, `template_id`, `name`, `period_key` e.g. `2026-12-17` / `2026-W51` / `2026-Q4`, `instance`, `created_for`, `expires_at`, `points`, `scoring` snapshot, `status`, `completed_at`, `bonus_awarded`, `sink`, `sink_ref`)
- [ ] Enums: `Period`, `ScoringMode`, `TaskStatus` (`open | done | missed | skipped`).
- [ ] `HabitTemplate.from_dict()` / `to_dict()` with one validation path and clear errors (unknown key, bad type, timer mode without a target, `on` entries that don't fit the period, duplicate dates).
- [ ] `load_templates(dir)` reads every `*.json` in the folder; a bad file is reported and skipped, not fatal to the whole run.
- [ ] `Task.from_template(template, period_key, instance)` takes the snapshot.
- [ ] Tests: round-trip, validation errors, bad file skipped, snapshot independence.

# Dependencies
##### Depends on
- [[Habit template format]]
##### Requires
- Nothing extra (stdlib)

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
- [[SQLite schema and repository]]
- [[Schedule engine - when is a task due]]
