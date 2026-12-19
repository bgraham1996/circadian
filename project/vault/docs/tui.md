---
type: doc
created: 2026-12-18
updated: 2026-12-18
tags: [docs, tui]
---

# The TUI

*`uv run circadia tui`. Code: `app/tui.py`, a Textual front-end over the same functions as the
[[cli]] (`apply_completion`, `undo_done`, [[populate]], collect, [[scoring]]); it holds no rules
of its own. Its look follows hourglass's TUI: a top bar with a badge and the clock, a centred
column of rounded hairline panels with their titles in the border, and a footer of keys.*

## What's on screen

| Panel | Shows |
|---|---|
| top bar | `circadia` badge (turns green when today is complete), how today is going, date and time |
| **today · Sat 19 Dec** | Today's tasks from daily habits: `○` open / `✓` done, points (`+1`, a streak bonus in yellow), and when and where it was ticked (`09:12 obsidian`) |
| **this week** | One row per weekly habit (or "longer periods" if months are mixed in): one mark per task this week (`✓` done, `○` open, `–` skipped, `·` still to come), `2/3` done, the last tick. Hidden when there's nothing |
| **activity** | A heatmap of the last weeks (as many as fit), one cell per day: **brightness** is the share of that day's tasks done, out of that day's own count (not a global scale), and **colour** is the score those tasks earned, pink (0) to cyan (the best day in view). Blank = no tasks, `·` = none done; today is underlined. Under it: a legend and done / perfect days / best day. `a` hides it. Code: `app/heatmap.py` |
| **habits** | Score, earned this week and this month; then each habit's last 10 periods (`●` done, `○` missed, `◐` open, `·` skipped), current and best streak, and completion rate. `h` hides it |
| **runs** | The newest populate/collect runs and how many problems each had. Hidden until `r` |

The view re-reads the database every 3 seconds, so `circadia done` or a populate run in another
shell shows up by itself, and it rolls over to the new day's tasks at midnight.

## Keys

| Key | Does |
|---|---|
| `j` / `k` (or arrows) | Move the selection |
| `space` (or `x`) | Tick the selected habit: its oldest open task this period. On a complete habit, untick instead |
| `u` | Untick the selected habit's latest tick |
| `p` | Populate now (collect, create due tasks, mark missed, write the [[habit-note]]) |
| `c` | Collect now (read ticks back from the note) |
| `t` | The templates: on/off, schedule, next due time, streak. `space` switches the highlighted one on or off; `esc` closes |
| `a` / `h` / `r` | Show or hide the activity / habits / runs panel |
| `?` | Help: every key and what the marks mean |
| `q` | Quit |

A tick from the TUI is recorded with `completed_via = tui` and scores exactly as a tick in
Obsidian. Like `circadia undo`, unticking a task that was ticked **in the note** warns you to
untick it there too, or the next collect ticks it again (see [[Undo unticks the habit note]]).

## Switching templates on and off

`space` in the templates dialog rewrites `active` in that template's JSON file (only that value;
the file is validated first and written atomically), exactly as `circadia templates enable|disable
ID` does. The next populate follows: an off template gets no new tasks, and tasks it already has
stay where they are. Switching one back on catches up only since the last populate run, so if
populate wasn't run while it was off, those days come back as missed (see [[populate]]).

## Theme

`ui.theme` in the [[configuration]]: `circadia` (default; a lavender accent and fixed colours) or
`terminal` (the same roles on your terminal's 16 ANSI colours, as hourglass's `terminal` theme).
Both leave the background clear, so the view sits on your terminal's own background, as
hourglass does with `theme = "terminal"`. The heatmap's pink → cyan scale is truecolour in both.

A day in the heatmap means the tasks **dated** that day: a weekly task created on Wednesday and
ticked on Saturday counts for Wednesday.
