---
FileType: 🚥 Dev Item
Type: Feature
Status: Backlog
Priority: 🟢
Bucket: api
Cycle: 
DependsOn: "[[Project codes]]"
StartDate: 
EndDate: 
tags: [api, integration, hourglass]
---
# Summary
**Parked** (Ben, 2026-12-17: "may be a cool feature in the future but not for now"). hourglass already tracks time with tags and project codes. A timer habit ("read 30 min") could be completed automatically from hourglass time instead of being ticked by hand. hourglass would effectively become a sink that only reports completions.

# Development Plan
- [ ] A template field: `credit_from = {tool = "hourglass", tag = "reading"}` or `project = "CODE"`.
- [ ] Read-only access to hourglass's database; never write to it.
- [ ] A collect-only sink: an hourglass total that reaches `target_minutes` completes the task; keyed on hourglass timer ids so re-runs are idempotent.
- [ ] Use hourglass's "tracked time" rule (top-level timers only) to avoid double-counting.

# Dependencies
##### Depends on
- [[Project codes]]
##### Requires
- hourglass's schema

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
-
