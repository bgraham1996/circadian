---
FileType: 🚥 Dev Item
Type: Feature
Status: Done
Priority: 🔴
Bucket: api
Cycle: "1"
DependsOn: "[[Sink interface - where tasks are sent]], [[Populate command]], [[Config service]]"
StartDate: 2026-12-18
EndDate: 2026-12-18
tags: [api, obsidian]
---
# Summary
Fill in `libs/apis/obsidian/export.py`: when populate runs, create a note of its own in your Obsidian vault (one per day, e.g. `Habits/2026-12-17.md`) listing that day's habits as a checklist, ready to tick off.

# Development Plan
- [x] Generic lib (`libs/apis/obsidian/export.py`): resolve a vault, create a note from a path pattern, and replace a **marked block** (`<!-- circadia:start -->` … `<!-- circadia:end -->`) without touching anything else in the note.
- [x] `app/sinks/obsidian.py`: render the tasks. The layout below is a **placeholder**: a proper note template comes later, so keep the rendering in one function that's easy to swap:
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
- [x] Re-running populate updates the block (new tasks added, ticks already made kept) and never duplicates lines.
- [x] Never write outside `vault_path`; `--dry-run` shows the note it would write.
- [x] Tests on a temp vault: note created, re-run idempotent, text around the block untouched, existing ticks preserved.

# Decisions
- **Populate creates a note listing that day's habits** (Ben, 2026-12-17).
- **Its own note** (Ben, 2026-12-17), not a section in your existing daily note. That makes the whole file circadia's, but the marked block is kept so anything you add around the list is safe.
- **Ticking is enough**, including for timer habits (Ben, 2026-12-17).
- **Write files directly** (Ben, 2026-12-17). No Local REST API for now; the sink reads and writes Markdown files in the vault.
- **The note template is deferred** (Ben, 2026-12-17). Cycle 1 uses the minimal placeholder layout above.
- **The Immrama vault, in a new `Habits/` folder** (Ben, 2026-12-17). The folder was created at `~/Vaults/Immrama/Immrama/Habits/` (empty) on 2026-12-17.
- Immrama has the Tasks plugin installed, so these `- [ ]` lines will also show up in any vault-wide Tasks query. Check that this is OK, or add a tag/filter to keep them out, when building this.

# Progress
- **2026-12-18:** built on branch `cycle-1/obsidian-sink`; 29 tests in `tests/test_obsidian.py` on temp vaults.
  - `libs/apis/obsidian/`: `reader.py` (`find_block`/`read_block` with strict marker checks, `parse_checklist`), `export.py` (`Vault.resolve` refuses paths that escape the vault, symlinks included; `replace_block`; `write_note` is atomic and skips unchanged notes so mtimes stay meaningful for collect).
  - `app/sinks/obsidian.py`: `send` writes `Habits/H-YYYY-MM-DD.md` (sink_ref = that path); `preview` returns the text without writing, used by `populate --dry-run`. Layout is in `render_line` / `render_new_note` / `render_block` only.
  - Merge rules on update: a ticked line is kept verbatim (the Tasks plugin's `✅ date` survives); done-elsewhere tasks are written ticked; a ticked line whose task is no longer sent stays until collect; hand-written lines inside the block are kept after the tasks; broken markers raise rather than guess.
  - Differences from the plan: frontmatter adds `created_by: circadia`; longer-period lines read "Read (30 min) (this week, from Mon 14 Dec)" instead of "1 of 2, until 31 Dec" (the task doesn't know its instance count, and two weekly instances would otherwise look identical); no note is created on a day with no tasks.
  - Dry-run against the real Immrama vault with a temp db/templates showed the expected note; nothing was written to the vault.
- **Open (Ben's call):** the Tasks plugin has no global filter, so these checkboxes will appear in vault-wide Tasks queries.
- Merged into `master` 2026-12-18. The Tasks-query question is tracked in `notes/todo.md`.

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
