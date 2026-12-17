---
FileType: 🚥 Dev Item
Type: Feature
Status: Planned
Priority: 🔴
Bucket: api
Cycle: "1"
DependsOn: 
StartDate: 
EndDate: 
tags: [api, sinks]
---
# Summary
Obsidian is the first place tasks are sent to be actioned, but not the only one planned. Define a small **sink** interface now so populate and collect don't know or care where tasks go, and new apis slot in later ([[More sinks - other apis]]).

# Development Plan
- [ ] `app/sinks/base.py`, a `Sink` protocol:
  - `name: str`
  - `send(day, tasks) -> dict[task_id, sink_ref]`: publish the tasks (create or update)
  - `collect(since) -> list[Completion]`: report which tasks were completed (`task_id`, `completed_at`, optional `minutes`)
  - `check() -> list[str]`: config/health problems, for `circadia doctor`-style output
- [ ] A registry: `sinks = ["obsidian"]` in config → sink instances, each with its own `[sinks.<name>]` settings.
- [ ] A `MemorySink` for tests.
- [ ] Generic, reusable pieces (file IO, markdown blocks) go in `libs/apis/<api>/`; circadia-specific mapping stays in `app/sinks/`.
- [ ] Tests: registry, unknown sink name, the memory sink round-trip.

# Decisions
- **Obsidian and other "apis" are where each task is sent to be actioned** (Ben, 2026-12-17).

# Dependencies
##### Depends on
- Nothing. This can start now.
##### Requires
- Nothing extra

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
- [[Populate command]]
- [[Obsidian sink - daily habit note]]
- [[Obsidian completions - reading ticks back]]
