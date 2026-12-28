from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from qvisus.core.errors import ConfigError
from qvisus.core.themes import THEMES, ThemeSpec


DashboardBuilder = Callable[..., Any]
RendererFactory = Callable[..., Any]
ComponentBuilder = Callable[..., Any]


@dataclass(slots=True)
class Registry:
    dashboards: dict[str, DashboardBuilder] = field(default_factory=dict)
    renderers: dict[str, RendererFactory] = field(default_factory=dict)
    components: dict[str, ComponentBuilder] = field(default_factory=dict)
    themes: dict[str, ThemeSpec] = field(default_factory=lambda: dict(THEMES))

    def register_dashboard(self, dashboard_id: str, builder: DashboardBuilder) -> None:
        self._register(self.dashboards, dashboard_id, builder)

    def register_renderer(self, renderer_id: str, factory: RendererFactory) -> None:
        self._register(self.renderers, renderer_id, factory)

    def register_component(self, component_id: str, builder: ComponentBuilder) -> None:
        self._register(self.components, component_id, builder)

    def register_theme(self, theme: ThemeSpec) -> None:
        if theme.theme_id in self.themes:
            raise ConfigError(f"theme already registered: {theme.theme_id}")
        self.themes[theme.theme_id] = theme

    @staticmethod
    def _register(target: dict[str, Any], name: str, value: Any) -> None:
        if name in target:
            raise ConfigError(f"duplicate registry key: {name}")
        target[name] = value

