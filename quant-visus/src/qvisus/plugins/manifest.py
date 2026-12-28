from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PluginManifest:
    plugin_id: str
    module: str
    enabled: bool = True

