---
FileType: 🚥 Dev Item
Type: Feature
Status: Done
Priority: 🔴
Bucket: api
Cycle: "1"
DependsOn: 
StartDate: 2026-12-18
EndDate: 2026-12-18
tags: [api, sinks]
---
# Summary
Obsidian is the first place tasks are sent to be actioned, but not the only one planned. Define a small **sink** interface now so populate and collect don't know or care where tasks go, and new apis slot in later ([[More sinks - other apis]]).

# Development Plan
- [x] `app/sinks/base.py`, a `Sink` protocol:
  - `name: str`
  - `send(day, tasks) -> dict[task_id, sink_ref]`: publish the tasks (create or update)
  - `collect(since) -> list[Completion]`: report which tasks were completed (`task_id`, `completed_at`, optional `minutes`)
  - `check() -> list[str]`: config/health problems, for `circadia doctor`-style output
- [x] A registry: `sinks = ["obsidian"]` in config → sink instances, each with its own `[sinks.<name>]` settings.
- [x] A `MemorySink` for tests.
- [x] Generic, reusable pieces (file IO, markdown blocks) go in `libs/apis/<api>/`; circadia-specific mapping stays in `app/sinks/`.
- [x] Tests: registry, unknown sink name, the memory sink round-trip.

# Decisions
- **Obsidian and other "apis" are where each task is sent to be actioned** (Ben, 2026-12-17).

# Progress
- **2026-12-18:** built on branch `cycle-1/config-and-sinks`, in `app/sinks/`:
  - `base.py`: `Sink` protocol (`name`, `send`, `collect`, `check`), `Completion(task_id, completed_at, minutes)`, `SinkError`. `send` requires stored tasks (`task.id` set) and must be idempotent.
  - `registry.py`: `SinkSpec(name, settings_cls, factory)`, `register`, `build_sinks(names, settings)`, `UnknownSinkError`. Built-ins are registered in `app/sinks/__init__.py`.
  - `memory.py`: `MemorySink` with `tick()`/`untick()` helpers that play the user.
  - `obsidian.py`: `ObsidianSettings` + `ObsidianSink.check()` (vault exists and is a vault, `note_path` has `{date}`, is relative, `.md`, folder exists) and `note_for(day)`. `send`/`collect` raise NotImplementedError until [[Obsidian sink - daily habit note]] and [[Obsidian completions - reading ticks back]].
  - Nothing generic needed for `libs/apis/obsidian/` yet; its stubs wait for the Obsidian sink item.

- Merged into `master` 2026-12-18.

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
