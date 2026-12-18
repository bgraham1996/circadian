---
FileType: 🚥 Dev Item
Type: Enhancement
Status: Backlog
Priority: 🟡
Bucket: api
Cycle: 
DependsOn: 
StartDate: 
EndDate: 
tags: [api, obsidian, decision]
---
# Summary
Immrama's Tasks plugin has no global filter, so every `- [ ]` line in the daily habit notes shows up in vault-wide Tasks queries alongside real tasks. Needs Ben's call on how to keep them apart.

# Development Plan
- [ ] Decide (Ben): (a) leave it; (b) circadia adds a `#habit` tag to each line so queries can use `tags do not include #habit` (recommended: only touches circadia's own lines); (c) set a Tasks global filter (affects every task in the vault).
- [ ] If (b): add the tag in `render_line` (`app/sinks/obsidian.py`), keep collect's parsing tolerant of it, and update [[habit-note]].

# Dependencies
##### Depends on
- Nothing.
##### Requires
- Nothing extra

# Links
##### Relevant Docs
- [[roadmap]]
- [[Obsidian sink - daily habit note]]
- [[habit-note]]
##### Prerequisite for
-
