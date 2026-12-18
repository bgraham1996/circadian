"""Sink registry: sink name → its settings class and how to build it.

Config names the sinks to use (`circadia: sinks: [obsidian]`) and may hold a
`sinks.<name>` section for each. Adding a sink = write it + `register()` it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .base import Sink


@dataclass(frozen=True)
class SinkSpec:
    name: str
    settings_cls: type
    factory: Callable[[Any], Sink]


class UnknownSinkError(KeyError):
    def __init__(self, name: str):
        self.name = name
        super().__init__(f"unknown sink {name!r} (known: {', '.join(registered()) or 'none'})")

    def __str__(self) -> str:  # KeyError's default repr-quotes the message
        return self.args[0]


_REGISTRY: dict[str, SinkSpec] = {}


def register(spec: SinkSpec) -> None:
    if spec.name in _REGISTRY and _REGISTRY[spec.name] != spec:
        raise ValueError(f"a different sink is already registered as {spec.name!r}")
    _REGISTRY[spec.name] = spec


def registered() -> tuple[str, ...]:
    return tuple(sorted(_REGISTRY))


def get_spec(name: str) -> SinkSpec:
    try:
        return _REGISTRY[name]
    except KeyError:
        raise UnknownSinkError(name) from None


def build_sinks(names: Iterable[str], settings: Mapping[str, Any]) -> list[Sink]:
    """Instantiate the named sinks, in order, each with its settings (or its defaults)."""
    sinks: list[Sink] = []
    for name in names:
        spec = get_spec(name)
        sinks.append(spec.factory(settings.get(name, spec.settings_cls())))
    return sinks
