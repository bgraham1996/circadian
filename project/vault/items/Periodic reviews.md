---
FileType: 🚥 Dev Item
Type: Feature
Status: Backlog
Priority: 🟢
Bucket: core
Cycle: "3"
DependsOn: "[[Stats and history report]], [[Obsidian sink - daily habit note]]"
StartDate: 
EndDate: 
tags: [core, obsidian, reports]
---
# Summary
At the end of each week, month, quarter and year, write a review: what was completed and missed, streaks, score earned and used, best and worst habits. The reviews go into Obsidian like the daily habit notes do.

# Development Plan
- [ ] `circadia review week|month|quarter|year [--period …]` prints the review.
- [ ] Populate generates the review automatically when a period closes and sends it to the sinks (in Obsidian, a note per period, next to the daily habit notes).
- [ ] Compare with the previous period ("+12% vs last week").
- [ ] A section left blank for your own reflection.
- [ ] Tests on fixed fixtures across period boundaries.

# Dependencies
##### Depends on
- [[Stats and history report]]
- [[Obsidian sink - daily habit note]]
##### Requires
- Nothing extra

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
-
