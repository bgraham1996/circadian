# Overview

habit system

## Purpose

circadia turns habits into tasks you tick off where you already work. Each habit is a small JSON
template (when it happens, how often, how many points). Every day circadia creates that day's
tasks, writes them as a checklist into a note in the Immrama Obsidian vault, reads the ticks back,
and keeps streaks and a score. It's for Ben's own habits, run from the terminal on one machine.

## How to use it

- [[cli]]: the `circadia` command (the README has a quickstart)
- [[habit-template-format]]: writing a habit template
- [[configuration]]: the config file and sinks
- [[populate]]: what a daily run does
- [[habit-note]]: the note in Obsidian, and ticking off
- [[scoring]]: score, streaks and the streak bonus

## Docs vs. wiki

- **`docs/`** (here) — feature-facing: what the project does and how to use it.
- **`wiki/`** — engineering-facing: architecture, decisions, dev process.
