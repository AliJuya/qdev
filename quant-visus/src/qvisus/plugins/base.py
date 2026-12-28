from __future__ import annotations

from typing import Protocol

from qvisus.core.registry import Registry


class QVisusPlugin(Protocol):
    def register(self, registry: Registry) -> None:
        """Register dashboards, components, sources, or renderers."""

