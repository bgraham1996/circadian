"""obsidian — read and write notes in an Obsidian vault directly (no plugin or REST API).

`reader.py`: marked blocks and checklist items. `export.py`: a vault guard,
block replacement and atomic writes. No app logic lives here.
"""

from .export import Vault, VaultError, read_note, replace_block, write_note
from .reader import BlockError, ChecklistItem, find_block, parse_checklist, read_block

__all__ = [
    "BlockError", "ChecklistItem", "Vault", "VaultError", "find_block", "parse_checklist", "read_block",
    "read_note", "replace_block", "write_note",
]
