---
FileType: 🚥 Dev Item
Type: Feature
Status: Backlog
Priority: 🟢
Bucket: data
Cycle: "3"
DependsOn: "[[SQLite schema and repository]]"
StartDate: 
EndDate: 
tags: [data, integration]
---
# Summary
Templates already have `project_codes`, and the vault metadata now has `project-code: CIRC001`. Make the codes real: copy them onto each task at creation, filter and group by them, and line them up with the codes your other tools use.

# Development Plan
- [ ] Decide the code scheme: free text (hourglass's choice) or a registry of `ABCD001`-style codes like `CIRC001`.
- [ ] A `task_projects` link table, filled by populate from the template (snapshotted like the points).
- [ ] `circadia today -P CODE`, `circadia stats --by project`, `circadia projects`.
- [ ] Sinks can show codes (e.g. `#CIRC001` on the Obsidian line).
- [ ] Tests: snapshot at creation, filter, grouping.

# Decisions
- *Deferred* (Ben, 2026-12-17): the code scheme, and whether codes are shared with hourglass and project-registry, will be decided when cycle 3 starts.

# Dependencies
##### Depends on
- [[SQLite schema and repository]]
##### Requires
- Agreement on a cross-tool project code scheme

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
- [[Hourglass integration - timer habits from tracked time]]
