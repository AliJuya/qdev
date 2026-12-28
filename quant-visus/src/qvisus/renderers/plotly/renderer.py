from __future__ import annotations

from dataclasses import is_dataclass
from decimal import Decimal
import html
import json
from typing import Any

from qvisus.contracts.market import MarketFrame
from qvisus.contracts.overlays import OverlaySpec
from qvisus.contracts.panels import PanelSpec
from qvisus.core.context import RenderContext
from qvisus.core.errors import RenderError
from qvisus.core.specs import ComponentSpec, DashboardSpec
from qvisus.core.themes import DARK_THEME


class PlotlyRenderer:
    """Render dashboard specs as HTML using plotly.js in the browser."""

    plotly_cdn = "https://cdn.plot.ly/plotly-2.35.2.min.js"

    def render(self, dashboard: DashboardSpec, context: RenderContext | None = None) -> str:
        ctx = context or RenderContext(theme=DARK_THEME)
        component_markup: list[str] = []
        chart_scripts: list[str] = []
        item_widths = {item.component_id: item.width for item in dashboard.layout.items}

        for component in dashboard.components:
            width = item_widths.get(component.component_id, 12)
            markup, script = self._render_component(component, width=width, context=ctx)
            component_markup.append(markup)
            if script:
                chart_scripts.append(script)

        theme = ctx.theme
        return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(dashboard.title)}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet" />
  <script src="{self.plotly_cdn}"></script>
  <style>
    :root {{
      --bg: {theme.background};
      --paper: {theme.paper};
      --text: {theme.text};
      --grid: {theme.grid};
      --accent: {theme.accent};
      --positive: {theme.positive};
      --negative: {theme.negative};
      --muted: {theme.muted};
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      color: var(--text);
      background:
        radial-gradient(circle at top left, rgba(79, 209, 197, 0.14), transparent 26%),
        radial-gradient(circle at top right, rgba(255, 107, 107, 0.12), transparent 22%),
        linear-gradient(180deg, #0b1020 0%, var(--bg) 35%, #0a0f1c 100%);
      font-family: "IBM Plex Sans", "Segoe UI", sans-serif;
    }}
    .shell {{
      max-width: 1480px;
      margin: 0 auto;
      padding: 28px 20px 40px;
    }}
    .header {{
      margin-bottom: 20px;
      padding: 20px 22px;
      border: 1px solid rgba(255,255,255,0.08);
      border-radius: 18px;
      background: linear-gradient(180deg, rgba(255,255,255,0.05), rgba(255,255,255,0.02));
      backdrop-filter: blur(10px);
    }}
    .eyebrow {{
      font-family: "IBM Plex Mono", monospace;
      font-size: 12px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--accent);
    }}
    h1 {{
      margin: 10px 0 0;
      font-size: clamp(28px, 4vw, 42px);
      line-height: 1.05;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(12, minmax(0, 1fr));
      gap: 18px;
    }}
    .card {{
      grid-column: span 12;
      background: rgba(17, 25, 49, 0.84);
      border: 1px solid rgba(255,255,255,0.08);
      border-radius: 18px;
      padding: 18px;
      box-shadow: 0 16px 48px rgba(0,0,0,0.24);
    }}
    .metric .label {{
      color: var(--muted);
      font-size: 13px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }}
    .metric .value {{
      margin-top: 8px;
      font-size: clamp(26px, 3vw, 36px);
      font-weight: 600;
    }}
    .metric .subtitle {{
      margin-top: 8px;
      color: var(--muted);
      font-size: 13px;
    }}
    .card h2 {{
      margin: 0 0 14px;
      font-size: 18px;
    }}
    .plot {{
      width: 100%;
      min-height: 360px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 14px;
    }}
    th, td {{
      padding: 10px 12px;
      border-bottom: 1px solid rgba(255,255,255,0.08);
      text-align: left;
      vertical-align: top;
    }}
    th {{
      color: var(--muted);
      font-weight: 500;
      text-transform: uppercase;
      font-size: 12px;
      letter-spacing: 0.06em;
    }}
    @media (max-width: 900px) {{
      .card[data-span="3"], .card[data-span="4"], .card[data-span="6"] {{
        grid-column: span 12;
      }}
    }}
  </style>
</head>
<body>
  <div class="shell">
    <div class="header">
      <div class="eyebrow">QuantVisus</div>
      <h1>{html.escape(dashboard.title)}</h1>
    </div>
    <div class="grid">
      {''.join(component_markup)}
    </div>
  </div>
  <script>
    {''.join(chart_scripts)}
  </script>
</body>
</html>"""

    def _render_component(self, component: ComponentSpec, *, width: int, context: RenderContext) -> tuple[str, str]:
        if component.kind in {"candlestick", "line_panel", "equity_curve", "drawdown_curve"}:
            div_id = f"plot-{component.component_id}"
            config = self._chart_config(component, context=context)
            script = (
                f"Plotly.newPlot("
                f"{json.dumps(div_id)},"
                f"{json.dumps(config['data'])},"
                f"{json.dumps(config['layout'])},"
                f"{json.dumps(config['config'])}"
                f");"
            )
            markup = (
                f'<section class="card" data-span="{width}" style="grid-column: span {width};">'
                f'{f"<h2>{html.escape(component.title)}</h2>" if component.title else ""}'
                f'<div id="{html.escape(div_id)}" class="plot"></div>'
                f"</section>"
            )
            return markup, script
        if component.kind == "metric_card":
            payload = component.payload
            subtitle = payload.get("subtitle")
            markup = (
                f'<section class="card metric" data-span="{width}" style="grid-column: span {width};">'
                f'<div class="label">{html.escape(str(payload["label"]))}</div>'
                f'<div class="value">{html.escape(str(payload["value"]))}</div>'
                f'{f"<div class=\"subtitle\">{html.escape(str(subtitle))}</div>" if subtitle else ""}'
                f"</section>"
            )
            return markup, ""
        if component.kind == "table":
            payload = component.payload
            columns = tuple(payload["columns"])
            rows = tuple(payload["rows"])
            header = "".join(f"<th>{html.escape(str(column))}</th>" for column in columns)
            body_rows = []
            for row in rows:
                body_rows.append("<tr>" + "".join(f"<td>{html.escape(str(row.get(column, '-')))}</td>" for column in columns) + "</tr>")
            markup = (
                f'<section class="card" data-span="{width}" style="grid-column: span {width};">'
                f'{f"<h2>{html.escape(component.title)}</h2>" if component.title else ""}'
                f"<table><thead><tr>{header}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"
                f"</section>"
            )
            return markup, ""
        if component.kind == "broker_health":
            payload = component.payload["snapshot"]
            rows = [
                ("connected", payload.connected),
                ("lag_ms", payload.event_stream_lag_ms),
                ("warnings", ", ".join(payload.warnings) if payload.warnings else "-"),
            ]
            header = "<th>field</th><th>value</th>"
            body = "".join(f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>" for k, v in rows)
            markup = (
                f'<section class="card" data-span="{width}" style="grid-column: span {width};">'
                f"<h2>Broker Health</h2><table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></section>"
            )
            return markup, ""
        raise RenderError(f"unsupported component kind: {component.kind}")

    def _chart_config(self, component: ComponentSpec, *, context: RenderContext) -> dict[str, Any]:
        theme = context.theme
        if component.kind == "candlestick":
            market = component.payload["market"]
            overlays = component.payload.get("overlays", ())
            panels = component.payload.get("panels", ())
            return self._candlestick_chart(market, overlays=overlays, panels=panels, theme=context.theme)
        if component.kind in {"line_panel", "equity_curve", "drawdown_curve"}:
            panel = component.payload["panel"]
            traces = []
            for series in panel.series:
                traces.append({
                    "type": "scatter",
                    "mode": "lines",
                    "name": series.label,
                    "x": [point.ts.isoformat() for point in series.points],
                    "y": [self._json_value(point.value) for point in series.points],
                    "line": {"color": series.color or theme.accent, "width": 2},
                })
            return {
                "data": traces,
                "layout": {
                    "paper_bgcolor": theme.paper,
                    "plot_bgcolor": theme.paper,
                    "font": {"color": theme.text},
                    "margin": {"l": 48, "r": 24, "t": 24, "b": 40},
                    "xaxis": {"gridcolor": theme.grid},
                    "yaxis": {"gridcolor": theme.grid},
                    "legend": {"orientation": "h"},
                },
                "config": {"responsive": True, "displayModeBar": False},
            }
        raise RenderError(f"unsupported chart component kind: {component.kind}")

    def _candlestick_chart(
        self,
        market: MarketFrame,
        *,
        overlays: tuple[OverlaySpec, ...],
        panels: tuple[PanelSpec, ...],
        theme,
    ) -> dict[str, Any]:
        candles = market.candles
        x = [candle.ts.isoformat() for candle in candles]
        data: list[dict[str, Any]] = [{
            "type": "candlestick",
            "name": market.symbol,
            "x": x,
            "open": [self._json_value(candle.open) for candle in candles],
            "high": [self._json_value(candle.high) for candle in candles],
            "low": [self._json_value(candle.low) for candle in candles],
            "close": [self._json_value(candle.close) for candle in candles],
            "xaxis": "x",
            "yaxis": "y",
            "increasing": {"line": {"color": theme.positive}},
            "decreasing": {"line": {"color": theme.negative}},
        }]

        for overlay in overlays:
            if not overlay.markers:
                continue
            data.append({
                "type": "scatter",
                "mode": "markers+text",
                "name": overlay.kind,
                "x": [marker.ts.isoformat() for marker in overlay.markers],
                "y": [self._json_value(marker.value) for marker in overlay.markers],
                "text": [marker.label for marker in overlay.markers],
                "textposition": "top center",
                "marker": {
                    "size": 10,
                    "color": [marker.color or theme.accent for marker in overlay.markers],
                    "line": {"width": 1, "color": theme.paper},
                },
                "xaxis": "x",
                "yaxis": "y",
            })

        layout: dict[str, Any] = {
            "paper_bgcolor": theme.paper,
            "plot_bgcolor": theme.paper,
            "font": {"color": theme.text},
            "margin": {"l": 48, "r": 24, "t": 24, "b": 40},
            "legend": {"orientation": "h"},
        }

        row_weights = [2] + [1 for _ in panels]
        total_weight = sum(row_weights)
        current_top = 1.0
        for index, weight in enumerate(row_weights, start=1):
            height = weight / total_weight
            bottom = max(0.0, current_top - height + 0.02)
            axis_suffix = "" if index == 1 else str(index)
            layout[f"xaxis{axis_suffix}"] = {
                "anchor": f"y{axis_suffix}",
                "gridcolor": theme.grid,
                "matches": "x" if index > 1 else None,
                "showticklabels": index == len(row_weights),
            }
            layout[f"yaxis{axis_suffix}"] = {
                "domain": [bottom, current_top],
                "gridcolor": theme.grid,
                "title": market.symbol if index == 1 else panels[index - 2].title,
            }
            current_top = bottom - 0.03

        for panel_index, panel in enumerate(panels, start=2):
            xaxis_name = f"x{panel_index}"
            yaxis_name = f"y{panel_index}"
            for series in panel.series:
                data.append({
                    "type": "scatter",
                    "mode": "lines",
                    "name": series.label,
                    "x": [point.ts.isoformat() for point in series.points],
                    "y": [self._json_value(point.value) for point in series.points],
                    "line": {"color": series.color or theme.accent, "width": 2},
                    "xaxis": xaxis_name,
                    "yaxis": yaxis_name,
                })

        return {
            "data": data,
            "layout": layout,
            "config": {"responsive": True, "displayModeBar": False},
        }

    @staticmethod
    def _json_value(value: Any) -> Any:
        if isinstance(value, Decimal):
            return float(value)
        if is_dataclass(value):
            return str(value)
        return value
