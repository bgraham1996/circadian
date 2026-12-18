---
type: doc
created: 2026-12-18
updated: 2026-12-18
tags: [docs, scoring]
---

# Score and streaks

*How circadia turns done tasks into numbers. Code: `app/scoring.py` (`Scorer`). `circadia score`
will show these once [[CLI v1]] lands.*

## Score

**Score = points from done tasks + their streak bonuses + score entries.** "Score used" entries
are negative; adjustments can be either sign ([[Score ledger - score used]] adds the commands in
cycle 2).

Every number comes from the tasks themselves. Each task copied its points and rules from the
template when it was created, so editing a template never changes a past score, and streak bonuses
are stored on the task when they're earned.

## Streaks count periods

A habit's streak is the number of **periods in a row** in which every task was done: days for a
daily habit, weeks for a weekly one, quarters for a twice-a-quarter one (both tasks needed).

- **A missed task resets the streak to 0.** A task counts as missed once it has expired undone,
  which is also when populate marks it.
- **Today (or this week…) doesn't break the streak while it's still open.** A streak of 5 stays 5
  until today's task is done (6) or expires undone (0).
- **Gaps with no tasks don't break it.** A new or paused habit has no tasks for those days.
- Skipped tasks don't count either way.

Each habit has a **current** and a **best** streak, and a **completion rate**: done ÷ (done +
missed), with open tasks left out.

## Streak bonus

A template's `streak_length` and `streak_bonus` (see [[habit-template-format]]) set the bonus:
every time the streak reaches a multiple of `streak_length`, the task that completed that period
earns `streak_bonus` extra points. With `streak_length: 7, streak_bonus: 3`, days 7, 14, 21… each
earn 3 more. `streak_length: 0` means no bonus.

The bonus is worked out when collect marks the task done, and stored on it. Only the completion
that finishes its period can earn it (for a Monday-and-Thursday habit, that's whichever of the two
is done second).

## Asking about the past

Every number can be asked "as of" an earlier time: a task counts as done if it was completed by
then, missed if it had expired by then, and open otherwise.
