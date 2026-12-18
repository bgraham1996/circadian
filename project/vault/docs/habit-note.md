---
type: doc
created: 2026-12-18
updated: 2026-12-18
tags: [docs, obsidian]
---

# The daily habit note

*Each populate run writes today's habits into a note of its own in the Immrama vault:
`Habits/H-YYYY-MM-DD.md` (set by `sinks.obsidian.note_path`, see [[configuration]]). Code:
`app/sinks/obsidian.py` on top of `libs/apis/obsidian/`.*

```markdown
---
type: habits
date: 2026-12-18
created_by: circadia
---
# Habits — Fri 18 Dec

<!-- circadia:start -->
- [ ] Take vitamins <!-- task:142 -->
- [ ] Read (30 min) (this week, from Mon 14 Dec) <!-- task:143 -->
<!-- circadia:end -->
```

The `<!-- … -->` parts are hidden in reading view. The task id on each line is how circadia knows
which habit a tick belongs to, so leave it on the line.

## What's yours and what's circadia's

Only the lines between the two `circadia` markers are circadia's. Once the note exists, the
frontmatter and anything you write above or below the block are never touched.

Inside the block, each run:
- adds tasks that have appeared since the last run, and never duplicates a line
- keeps a line you've ticked exactly as you left it, including anything a plugin added (the Tasks
  plugin's `✅ 2026-12-18`)
- writes a task ticked if you completed it elsewhere (CLI, later the TUI)
- keeps a ticked line even if its task has since expired, so the tick isn't lost before it's read
- keeps any lines you added yourself, after circadia's

Daily habits come first, then longer-period ones (weekly, monthly, …), which stay on each day's note
until they're done or their period ends. Timer habits show their target but are completed by a tick.

A day with no tasks gets no note. If the markers are damaged (one deleted, or duplicated), circadia
stops and reports it rather than guessing; fix them by hand.

## Ticking off

Tick a box and the next `populate` (or `collect`) marks that task done. It uses the time the note
was last saved, or the Tasks plugin's `✅` date if that's earlier, so a box ticked at 23:50 still
counts even if circadia runs after midnight. A tick made after a task expired isn't counted, and
is reported.

Unticking a task that's already done doesn't undo it: circadia reports it and ticks the box again
on the next update. Lines without a task id, and `[-]` (cancelled) boxes, are ignored.

## Not yet

- Scores and streaks from those ticks come with the scoring item.
- The layout is a placeholder until the note template is designed.
- The Tasks plugin has no global filter in Immrama, so these checkboxes show up in vault-wide Tasks
  queries.
