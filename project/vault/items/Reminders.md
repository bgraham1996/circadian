---
FileType: 🚥 Dev Item
Type: Feature
Status: Backlog
Priority: 🟢
Bucket: infra
Cycle: "3"
DependsOn: "[[Scheduled populate runs]]"
StartDate: 
EndDate: 
tags: [infra, notifications]
---
# Summary
A nudge for tasks that are still open late in their period: in the evening for daily tasks, and in the last week for monthly or quarterly ones.

# Development Plan
- [ ] A reminder rule per template (optional `remind_at`, or a global evening time in config).
- [ ] The scheduled run checks for open tasks past their reminder time and sends a macOS notification (`osascript` / `terminal-notifier`), once per task.
- [ ] Quiet hours in config; per-template opt-out.
- [ ] Notifications could later be their own sink ([[More sinks - other apis]]).
- [ ] Tests for the "what to remind" logic; the notifier is a thin, swappable function.

# Dependencies
##### Depends on
- [[Scheduled populate runs]]
##### Requires
- macOS notifications

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
-
