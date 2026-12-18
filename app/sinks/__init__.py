"""Sinks: where tasks are sent to be actioned. Importing this registers the built-ins."""

from .base import Completion, Sink, SinkError
from .memory import MemorySettings, MemorySink
from .obsidian import ObsidianSettings, ObsidianSink
from .registry import SinkSpec, UnknownSinkError, build_sinks, get_spec, register, registered

register(SinkSpec("memory", MemorySettings, MemorySink))
register(SinkSpec("obsidian", ObsidianSettings, ObsidianSink))

__all__ = [
    "Completion", "MemorySettings", "MemorySink", "ObsidianSettings", "ObsidianSink", "Sink",
    "SinkError", "SinkSpec", "UnknownSinkError", "build_sinks", "get_spec", "register", "registered",
]
