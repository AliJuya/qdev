from __future__ import annotations

from pathlib import Path

from qvisus.core.context import RenderContext
from qvisus.core.specs import DashboardSpec
from qvisus.renderers.plotly.renderer import PlotlyRenderer


class HtmlReportRenderer:
    def __init__(self, plot_renderer: PlotlyRenderer | None = None) -> None:
        self.plot_renderer = plot_renderer or PlotlyRenderer()

    def export(self, dashboard: DashboardSpec, path: str | Path, context: RenderContext | None = None) -> Path:
        output = Path(path)
        output.write_text(self.plot_renderer.render(dashboard, context=context), encoding="utf-8")
        return output

