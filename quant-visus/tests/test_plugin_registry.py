from __future__ import annotations

from qvisus.core.registry import Registry
from qvisus.plugins.registry import PluginRegistry


class DummyPlugin:
    def register(self, registry: Registry) -> None:
        registry.register_dashboard("dummy", lambda: None)


def test_plugin_registry_registers_dashboard_extensions() -> None:
    registry = Registry()
    plugins = PluginRegistry()
    plugins.register_plugin("dummy", DummyPlugin(), registry=registry)
    assert "dummy" in registry.dashboards

