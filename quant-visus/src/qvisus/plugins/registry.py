from __future__ import annotations

from dataclasses import dataclass, field

from qvisus.core.registry import Registry
from qvisus.plugins.base import QVisusPlugin


@dataclass(slots=True)
class PluginRegistry:
    plugins: dict[str, QVisusPlugin] = field(default_factory=dict)

    def register_plugin(self, plugin_id: str, plugin: QVisusPlugin, *, registry: Registry) -> None:
        if plugin_id in self.plugins:
            raise ValueError(f"plugin already registered: {plugin_id}")
        plugin.register(registry)
        self.plugins[plugin_id] = plugin

