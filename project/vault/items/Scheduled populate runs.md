---
FileType: 🚥 Dev Item
Type: Feature
Status: Backlog
Priority: 🔴
Bucket: infra
Cycle: "2"
DependsOn: "[[Populate command]], [[CLI v1]]"
StartDate: 
EndDate: 
tags: [infra, launchd]
---
# Summary
Make populate run by itself so the 00:30 "take vitamins" task appears without you doing anything. Templates can have different `create_at` times, so the run has to happen at each of them, or often enough to cover them.

# Development Plan
- [ ] `circadia schedule install` writes a launchd agent (`~/Library/LaunchAgents/…circadia.populate.plist`) that runs `circadia populate`:
  - option A: at each distinct `create_at` across the active templates (regenerated when templates change)
  - option B: every 15 minutes; populate's idempotence makes extra runs harmless
  - recommend B: simpler, and it catches up after sleep
- [ ] `circadia schedule status | uninstall`; nothing is installed without the command being run.
- [ ] Logs to `~/.local/state/circadia/populate.log`; the `runs` table records each run.
- [ ] A lock file so overlapping runs can't race.
- [ ] Tests: plist generation, the lock; a manual check that launchd fires it.

# Notes from cycle 1 (2026-12-18)
- populate is idempotent and catches up (cycle 1), so option B holds. It has **no lock yet**: two overlapping runs could both try to create the same task (the unique key makes the second a no-op) and write the note twice; still worth the lock file.

# Dependencies
##### Depends on
- [[Populate command]]
- [[CLI v1]]
##### Requires
- macOS launchd

# Links
##### Relevant Docs
- [[roadmap]]
- [[Cycle 2]]
##### Prerequisite for
- [[Reminders]]
