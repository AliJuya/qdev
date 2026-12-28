from __future__ import annotations

from pathlib import Path

from qvisus.core.context import RenderContext
from qvisus.core.specs import DashboardSpec
from qvisus.reports.html import export_html


def export_dashboard(dashboard: DashboardSpec, *, path: str | Path, context: RenderContext | None = None) -> Path:
    return export_html(dashboard, path=path, context=context)
