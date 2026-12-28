from __future__ import annotations

from importlib import import_module

from qvisus.plugins.base import QVisusPlugin


def load_plugin(dotted_path: str) -> QVisusPlugin:
    module_name, _, attr_name = dotted_path.partition(":")
    module = import_module(module_name)
    plugin = getattr(module, attr_name)
    return plugin() if callable(plugin) else plugin

