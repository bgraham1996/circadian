"""config — typed, validated, read-only YAML config.

`config.py` builds frozen dataclass sections from dicts (the app declares its
keys); `config_service.py` finds and reads the file. No app logic lives here.
"""

from .config import ConfigError, Section, as_dict, build_section
from .config_service import find_config_file, read_yaml

__all__ = ["ConfigError", "Section", "as_dict", "build_section", "find_config_file", "read_yaml"]
