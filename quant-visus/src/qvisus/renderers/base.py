from __future__ import annotations

from typing import Protocol

from qvisus.core.context import RenderContext
from qvisus.core.specs import DashboardSpec


class Renderer(Protocol):
    def render(self, dashboard: DashboardSpec, context: RenderContext | None = None) -> str:
        """Render a dashboard spec into an output string."""

