---
type: wiki
subtype: design
created: 2026-12-17
updated: 2026-12-18
tags: [design, plan, roadmap]
---

# Roadmap

*The plan for circadia across its first cycles: the model, what each cycle delivers, the build order, the decisions the items share, and the questions still open. Each feature's own plan is in its dev item on the [[Dev Items]] board; each cycle has a note in `cycles/`.*

Status: **Cycle 1 closed** (built 2026-12-18, closed 2026-12-19; retro in [[Cycle 1]]). **Cycle 2 in progress**: the TUI ([[tui]]) and `templates enable|disable` are merged. The plan was made on 2026-12-17 (three rounds of Ben's answers); decisions made while building are listed under *Decided while building* below. User docs: [[cli]], [[tui]], [[habit-template-format]], [[configuration]], [[populate]], [[habit-note]], [[scoring]]. Engineering overview: [[design]].

## How circadia works

```mermaid
flowchart LR
  T[Habit templates<br/>JSON, active or not] --> P[populate run]
  P -->|one task per due instance,<br/>points copied in| DB[(tasks in SQLite)]
  P --> S[Sinks: apis]
  S --> O[Obsidian: daily note<br/>listing today's habits]
  O -->|ticks read back| C[collect]
  C --> DB
  DB --> SC[Score, streaks, stats]
  U[score used entries] --> SC
```

1. **Templates** are JSON files, one per habit. Each says when its tasks are created (`create_at`, e.g. `00:30`), on which dates in its period (`on`: daily, Mon + Thu, the 1st and 15th, two set dates a quarter…), and how it scores. A template is a recipe, not a live list. Only templates marked `active` produce tasks.
2. **`circadia populate`** is the main command. Each run checks which active templates are due and creates their **tasks** (habit instances) in the database. Each task gets a **copy of the template's points and rules at creation time**, so editing a template never changes past scores.
3. **Sinks** (the `libs/apis/` layer) are where tasks are sent to be actioned. The first one is **Obsidian**: populate creates a note with that day's habits as a checklist. Other apis can be added later.
4. **`circadia collect`** reads completions back from the sinks (ticked boxes in the Obsidian note) and marks those tasks done. Tasks can also be **checked off in the TUI** (or with `circadia done`) when you're not in Obsidian; the note catches up on the next run.
5. **Score** = points from completed tasks (with the streak bonus stored on the task when it's earned), minus **score used** entries you record. Points are just a score for now.

There's no command per habit. You manage templates, and circadia handles the tasks.

## Cycles at a glance

| Cycle | Theme | Done when |
|---|---|---|
| [[Cycle 1]] | **Core loop**: templates → populate → Obsidian note → collect → score | Running `circadia populate` creates today's tasks and a daily note in Obsidian; ticking boxes and running `circadia collect` updates the score and streaks |
| [[Cycle 2]] | **Runs by itself**: scheduled runs, score used, Textual TUI, template management, stats | populate runs on its own at each template's time; you can spend score, and see and manage everything from a TUI |
| [[Cycle 3]] | **Joined up**: project codes, reviews, reminders, more sinks | Tasks carry project codes, period reviews write themselves, and tasks can go to other apis |
| Unscheduled | Hourglass integration (parked for now), Postgres sync | — |

## Cycle 1 build order

```mermaid
flowchart LR
  F[Habit template format] --> M[Habit template model]
  C[Config service] --> DB[SQLite schema and repository]
  M --> DB
  M --> S[Schedule engine]
  DB --> P[Populate command]
  S --> P
  SI[Sink interface] --> OS[Obsidian sink - daily habit note]
  SI --> OC[Obsidian completions]
  P --> OS
  OS --> OC
  OC --> SC[Scoring and streaks]
  P --> CLI[CLI v1]
  SC --> CLI
```

1. **Format first.** `base_habit.json` isn't valid JSON yet (unquoted keys, booleans as strings), and everything else reads it.
2. **Model, config and the sink interface** can go in parallel.
3. **Storage and the schedule engine.** The schedule engine is pure code ("which instances are due now?").
4. **Populate**: the heart of the tool. It's idempotent, so running it twice creates nothing new.
5. **Obsidian sink, then completions.** These close the loop.
6. **Scoring, then the click CLI** as a thin layer over everything.

## Decisions

### Decided (Ben, 2026-12-17)

- **`create_at` (was `time: "00:30"`)** is when a template's task is created. At 00:30 the "take vitamins" task for the day appears.
- **Period-based frequency.** The weekwise/monthwise/quarterwise/yearwise split means a habit can repeat N times per period: once a month, twice a quarter, and so on.
- **N per period = tasks on the dates set, each independent.** "Twice a quarter" lists two dates; the second task appears on its date whether or not the first was done.
- **The daily habit list is its own note** (one per day), not a section in your daily note.
- **Ticking is enough** for now, including for timer habits.
- **Tasks can be checked off from the TUI** as well as Obsidian.
- **Habit notes go in the Immrama vault**, in a new `Habits/` folder (`~/Vaults/Immrama/Immrama/Habits/`, created 2026-12-17).
- **Unticking a done task in Obsidian is reported, not undone**, for now.
- **The Obsidian sink writes files directly**, not through the Local REST API.
- **The habit note's template comes later.** Cycle 1 uses a minimal placeholder layout.
- **Interfaces: `click` for the CLI, `textual` for a TUI.**
- **Sinks.** Obsidian and other "apis" are where each task is sent to be actioned. Populate creates a note listing that day's habits.
- **Templates aren't live; tasks snapshot.** Each task created gets its own row in the database with its points (and scoring rules) copied in. Changing a template never rescores the past.
- **No command per habit.** Each run, the tool checks which templates are active and creates tasks.
- **Points are just a score**, but **"score used" entries** go into the database early (cycle 2).
- **Hourglass integration is parked.** It may come back later.

### Proposed, then built as proposed (2026-12-18)

- **Templates live in a configurable folder** (`templates_dir`, default `~/.config/circadia/habits/`). `app/habit_templates/base_habit.json` is the blank you copy from.
- **Populate catches up.** If the machine was off at 00:30, the next run creates whatever is due and hasn't been created yet. A unique key `(template, period, instance)` makes this safe.
- **A task's day is the day it was created for**, so the separate "day starts at 04:00" setting from the first draft is dropped. `create_at` already sets the day boundary.
- **Unfinished tasks expire at the end of their period.** An open daily task becomes `missed` when the day ends; a quarterly one when the quarter ends. A missed task breaks the streak. *(As built: the period ends at the next period's `create_at`, e.g. 00:30 to 00:30.)*
- **Streak bonuses are stored on the task** when it's completed (like the points), so they can't change retroactively either.
- **SQLite via `libs/db`**, with numbered SQL migrations (as in hourglass).
- **The CLI entry point is `circadia`** (`[project.scripts]` → `app/cli.py`). `main.py` stays the devenv router (`doctor | add-lib | …`).

### Decided while building (2026-12-18)

- **Config is YAML** (Ben), not TOML: `~/.config/circadia/config.yaml`, with commented defaults shipped as `app/config.default.yaml`. Adds PyYAML.
- **Habit notes are named `Habits/H-YYYY-MM-DD.md`** (Ben's edit to the default config).
- **Dates missing from a period fall on its last day** (31st → 30th, Feb 29 → Feb 28).
- **Catch-up only for habits that already have tasks**, so a new habit starts today rather than with a backlog of missed tasks.
- **"Missed" is judged by expiry time** (proposed; Ben to confirm): a task counts as missed once it has expired undone, which is when populate marks it. Lets past-dated questions work.
- **Streaks count periods**; gaps with no tasks don't break them; skipped tasks are neutral.
- **Stored times are UTC**; the schedule uses the machine's zone (`$TZ`, else /etc/localtime).
- **Ticks keep their source**: `completed_via` = `obsidian`, `cli` or `tui`. `circadia done` and collect share one code path.
- **Populate sends today's live tasks on every run** and the Obsidian sink only rewrites a note when it changed (instead of tracking "out of date").

## Open questions

None for cycles 1 and 2.

- **Deferred to cycle 3:** the cross-tool project code scheme, and which api is the second sink.
- **Tasks plugin:** the habit checkboxes show up in vault-wide Tasks queries (no global filter). Tracked as [[Keep habit checkboxes out of Tasks queries]].
- **"Missed = expired undone"** (see above): confirm or change.

## Related

- [[design]]: engineering notes
- [[Dev Items]]: the board
