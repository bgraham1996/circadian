---
FileType: 🚥 Dev Item
Type: Feature
Status: Backlog
Priority: 🟢
Bucket: api
Cycle: "3"
DependsOn: "[[Sink interface - where tasks are sent]]"
StartDate: 
EndDate: 
tags: [api, sinks]
---
# Summary
Obsidian is the first sink, and you mentioned other apis. Add a second one to prove the sink interface works and to get tasks where you'll see them.

# Development Plan
- [ ] Pick the next sink. Candidates:
  - Google Tasks or Calendar, via the local Go services in `ggl-services`
  - macOS Reminders
  - a phone push service (e.g. ntfy)
  - a JSON/HTTP endpoint for other tools
- [ ] Implement `send` / `collect` for it; generic API code in `libs/apis/<api>/`.
- [ ] Support several sinks at once: which sink owns a task's completion, and avoiding double-counting the same tick from two places.
- [ ] Tests with a fake API.

# Decisions
- *Deferred* (Ben, 2026-12-17): which api comes next will be decided when cycle 3 starts. Immrama already runs the `obsidian-local-rest-api` plugin, which is an option for talking to Obsidian live rather than through files. Ben finds it interesting, but the Obsidian sink writes files directly for now (2026-12-17).

# Dependencies
##### Depends on
- [[Sink interface - where tasks are sent]]
##### Requires
- Credentials and access for the chosen api

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
-
