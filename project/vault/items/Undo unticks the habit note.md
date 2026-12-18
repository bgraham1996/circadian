---
FileType: 🚥 Dev Item
Type: Enhancement
Status: Backlog
Priority: 🟢
Bucket: api
Cycle: 
DependsOn: 
StartDate: 
EndDate: 
tags: [api, obsidian, cli]
---
# Summary
`circadia undo` puts a task back to open, but a tick still in the Obsidian note is kept (the note keeps ticks until collect reads them) and the next collect marks it done again. Today `undo` just tells you to untick it in Obsidian as well.

# Development Plan
- [ ] Tell "ticked, not yet collected" apart from "ticked, collected, then undone": e.g. record the undo time and have collect ignore ticks in notes not edited since, or have `undo` rewrite the line unticked straight away.
- [ ] Same path for the TUI's undo.
- [ ] Tests: undo then collect leaves the task open; a fresh tick after undo still counts.

# Dependencies
##### Depends on
- Nothing.
##### Requires
- Nothing extra

# Links
##### Relevant Docs
- [[roadmap]]
- [[CLI v1]]
- [[TUI - today view]]
- [[cli]]
##### Prerequisite for
-
