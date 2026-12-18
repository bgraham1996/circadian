---
FileType: 🚥 Dev Item
Type: Tech-Debt
Status: Backlog
Priority: 🟢
Bucket: infra
Cycle: 
DependsOn: 
StartDate: 
EndDate: 
tags: [infra, packaging]
---
# Summary
The wheel's top-level packages are the generic names `app` and `libs` (from the devenv scaffold). Fine inside the project venv, but installing circadia globally (`uv tool install`) or alongside another scaffolded project would clash.

# Development Plan
- [ ] Move to a `circadia` package (or `circadia_app` + vendored libs) and update `[project.scripts]`, `[tool.hatch.build.targets.wheel]`, imports and tests.
- [ ] Check `uv run main.py doctor` and the devenv `add-lib` flow still work with the new layout.
- [ ] Only needed before a global install; until then it's harmless.

# Dependencies
##### Depends on
- Nothing.
##### Requires
- Nothing extra

# Links
##### Relevant Docs
- [[roadmap]]
- [[CLI v1]]
##### Prerequisite for
-
