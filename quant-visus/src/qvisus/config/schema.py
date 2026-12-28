from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class DashboardSourceConfig:
    kind: str
    options: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DashboardRenderConfig:
    dashboard_id: str
    title: str | None
    theme: str
    source: DashboardSourceConfig
    options: Mapping[str, Any] = field(default_factory=dict)

