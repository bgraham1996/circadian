---
type: doc
created: 2026-12-18
updated: 2026-12-18
tags: [docs, templates, format]
---

# Habit template format

*One JSON file per habit. circadia reads every `*.json` in the templates folder; each active template
produces tasks on the dates its schedule names. Validated by `HabitTemplate.from_dict` in
`app/data_models/habit.py`. `app/habit_templates/base_habit.json` is the blank to copy from.*

## Example

```json
{
  "version": 1,
  "id": "read",
  "name": "Read",
  "active": true,
  "tags": ["mind"],
  "project_codes": [],
  "schedule": {
    "create_at": "06:15",
    "period": "week",
    "on": ["mon", "thu"]
  },
  "scoring": {
    "mode": "timer",
    "target_minutes": 30,
    "points": 2,
    "streak_length": 4,
    "streak_bonus": 5
  }
}
```

This creates a "Read (30 min)" task at 06:15 every Monday and every Thursday, each worth 2 points.

## Fields

| Key | Required | Default | Meaning |
|---|---|---|---|
| `version` | yes | — | Format version. Always `1` for now. |
| `id` | yes | — | Unique across all templates, lowercase-with-dashes (`take-vitamins`). Tasks refer to it, so don't change it once tasks exist. |
| `name` | yes | — | What the task is called. |
| `active` | no | `true` | Only active templates produce tasks. Set `false` to pause a habit. |
| `tags` | no | `[]` | Free-form labels. |
| `project_codes` | no | `[]` | Project codes (e.g. `CIRC001`). The scheme is settled in cycle 3. |
| `schedule.period` | yes | — | `day`, `week`, `month`, `quarter` or `year`. |
| `schedule.create_at` | no | `"00:00"` | 24-hour `HH:MM`, when the task is created on each of its dates. |
| `schedule.on` | no | `[]` | The dates in the period that tasks are created on (below). |
| `scoring.mode` | no | `"binary"` | `binary` (done or not) or `timer`. |
| `scoring.target_minutes` | timer only | `0` | Shown on timer tasks. Required (> 0) for `timer`, must be `0` for `binary`. |
| `scoring.points` | no | `1` | Points for completing one task. |
| `scoring.streak_length` | no | `0` | Completions in a row that earn the bonus. `0` means no streak bonus. |
| `scoring.streak_bonus` | no | `0` | Extra points when a streak is reached. |

Numbers are whole numbers ≥ 0. Booleans are JSON `true`/`false`, not strings.

## `schedule.on`: which dates

**One task per entry.** "Twice a quarter" is two entries, and each task is independent: the second
one appears on its date whether or not the first was done. An empty list means one task at the start
of each period (every day, for `day`).

| Period | Entries look like | Example |
|---|---|---|
| `day` | none (must be empty) | `[]` |
| `week` | weekday names `mon`…`sun` (any case) | `["mon", "thu"]` |
| `month` | day numbers `1`–`31`, or `-1` for the last day | `[1, 15, -1]` |
| `quarter` | `m<month of quarter 1–3>-<DD>` | `["m1-15", "m3-01"]` |
| `year` | `MM-DD` (a real date; `02-29` is allowed) | `["03-21"]` |

The same date can't be listed twice.

## Rules

- **Templates aren't live.** A task copies the template's name and scoring when it's created, so
  editing a template only affects tasks created after the edit. Past scores never change.
- **Strict keys.** An unknown key (a typo like `"pionts"`) is an error, not silently ignored.
- **A bad file doesn't stop the run.** It's reported with every problem it has, and skipped. A second
  file reusing an `id` is skipped too.
- **Timer habits are completed by a tick**, like binary ones, for now. Recording minutes comes later.

## Dates that don't exist in every period

They fall on the last day instead of being skipped: `31` in a 30-day month is the 30th, `02-29`
outside a leap year is Feb 28, `m2-31` is the last day of the quarter's second month. Two entries
can then land on the same date (e.g. `[30, -1]` in February); they stay two separate tasks.

## When tasks appear and expire

Each task is created on its date at `create_at` (local time) and expires when the next period's
tasks would be created: the start of the next period at `create_at`. A daily habit at `00:30` runs
00:30 → 00:30; a weekly one created on Thursday expires at the start of next week.
