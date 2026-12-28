from __future__ import annotations

from pathlib import Path

from qvisus.core.context import RenderContext
from qvisus.core.specs import DashboardSpec
from qvisus.renderers.html.exporter import HtmlReportRenderer


def export_html(dashboard: DashboardSpec, *, path: str | Path, context: RenderContext | None = None) -> Path:
    return HtmlReportRenderer().export(dashboard, path, context=context)

