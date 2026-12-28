from __future__ import annotations

from typing import Protocol, runtime_checkable

from qsyntheke.visualization.dashboard import DashboardSpec


@runtime_checkable
class Visualizer(Protocol):
    def render(self, dashboard: DashboardSpec) -> str: ...

