---
FileType: 🚥 Dev Item
Type: Feature
Status: Planned
Priority: 🔴
Bucket: api
Cycle: "1"
DependsOn: "[[Sink interface - where tasks are sent]], [[Populate command]], [[Config service]]"
StartDate: 
EndDate: 
tags: [api, obsidian]
---
# Summary
Fill in `libs/apis/obsidian/export.py`: when populate runs, create a note of its own in your Obsidian vault (one per day, e.g. `Habits/2026-12-17.md`) listing that day's habits as a checklist, ready to tick off.

# Development Plan
- [ ] Generic lib (`libs/apis/obsidian/export.py`): resolve a vault, create a note from a path pattern, and replace a **marked block** (`<!-- circadia:start -->` … `<!-- circadia:end -->`) without touching anything else in the note.
- [ ] `app/sinks/obsidian.py`: render the tasks. The layout below is a **placeholder**: a proper note template comes later, so keep the rendering in one function that's easy to swap:
  ```markdown
  ---
  type: habits
  date: 2026-12-17
  ---
  # Habits — Wed 17 Dec

  <!-- circadia:start -->
  - [ ] Take vitamins <!-- task:142 -->
  - [ ] Read (30 min) <!-- task:143 -->
  - [ ] Quarterly review (1 of 2, until 31 Dec) <!-- task:118 -->
  <!-- circadia:end -->
  ```
  - Each line carries its task id so completions can be read back reliably.
  - Tasks from longer periods that are still open appear on each day's note until done or expired.
  - Timer habits show their target ("Read (30 min)") but are completed by a tick like any other.
  - Tasks completed elsewhere (TUI or CLI) are written as ticked the next time the note is updated, so the note matches the database.
- [ ] Re-running populate updates the block (new tasks added, ticks already made kept) and never duplicates lines.
- [ ] Never write outside `vault_path`; `--dry-run` shows the note it would write.
- [ ] Tests on a temp vault: note created, re-run idempotent, text around the block untouched, existing ticks preserved.

# Decisions
- **Populate creates a note listing that day's habits** (Ben, 2026-12-17).
- **Its own note** (Ben, 2026-12-17), not a section in your existing daily note. That makes the whole file circadia's, but the marked block is kept so anything you add around the list is safe.
- **Ticking is enough**, including for timer habits (Ben, 2026-12-17).
- **Write files directly** (Ben, 2026-12-17). No Local REST API for now; the sink reads and writes Markdown files in the vault.
- **The note template is deferred** (Ben, 2026-12-17). Cycle 1 uses the minimal placeholder layout above.
- **The Immrama vault, in a new `Habits/` folder** (Ben, 2026-12-17). The folder was created at `~/Vaults/Immrama/Immrama/Habits/` (empty) on 2026-12-17.
- Immrama has the Tasks plugin installed, so these `- [ ]` lines will also show up in any vault-wide Tasks query. Check that this is OK, or add a tag/filter to keep them out, when building this.

# Dependencies
##### Depends on
- [[Sink interface - where tasks are sent]]
- [[Populate command]]
- [[Config service]] (`vault_path`, `note_path`)
##### Requires
- The Immrama vault (`~/Vaults/Immrama/Immrama`), `Habits/` folder

# Links
##### Relevant Docs
- [[roadmap]]
##### Prerequisite for
- [[Obsidian completions - reading ticks back]]
- [[Periodic reviews]]
