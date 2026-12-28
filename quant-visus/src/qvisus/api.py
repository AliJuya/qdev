from __future__ import annotations

from pathlib import Path
from typing import Any

from qvisus.adapters.files import FileMarketAdapter
from qvisus.charts.builder import MarketChartBuilder
from qvisus.charts.matplotlib_renderer import MatplotlibChartRenderer
from qvisus.adapters.quantos import QuantOSArtifactAdapter
from qvisus.config.dashboard_loader import load_dashboard_config
from qvisus.config.themes import get_theme
from qvisus.core.context import RenderContext
from qvisus.core.errors import ConfigError
from qvisus.dashboards.backtest_dashboard import build_backtest_dashboard
from qvisus.dashboards.live_positions_dashboard import build_open_positions_dashboard
from qvisus.dashboards.run_dashboard import build_run_dashboard
from qvisus.dashboards.trade_viewer import build_trade_viewer
from qvisus.live.bridge_runtime import BridgeLiveRuntime
from qvisus.live.bridge_loader import build_bridge_from_profile
from qvisus.live.server import LiveServer
from qvisus.reports.export import export_dashboard
from qvisus.renderers.plotly.renderer import PlotlyRenderer
from qvisus.state.live_state import VisualStateStore


def render_backtest_run(run_dir: str | Path, *, output_path: str | Path | None = None, theme: str = "dark") -> str | Path:
    artifacts = QuantOSArtifactAdapter().load_run(run_dir)
    dashboard = build_backtest_dashboard(artifacts)
    context = RenderContext(theme=get_theme(theme))
    if output_path is None:
        return PlotlyRenderer().render(dashboard, context=context)
    return export_dashboard(dashboard, path=output_path, context=context)


def render_trade(
    run_dir: str | Path,
    *,
    trade_id: str,
    market_path: str | Path,
    output_path: str | Path | None = None,
    theme: str = "dark",
) -> str | Path:
    artifacts_adapter = QuantOSArtifactAdapter()
    trade = artifacts_adapter.load_trade(run_dir, trade_id)
    market = FileMarketAdapter().load_market_frame(market_path, symbol=trade.symbol)
    dashboard = build_trade_viewer(trade=trade, market=market)
    context = RenderContext(theme=get_theme(theme))
    if output_path is None:
        return PlotlyRenderer().render(dashboard, context=context)
    return export_dashboard(dashboard, path=output_path, context=context)


def build_market_chart(
    market: Any,
    *,
    timeframe: str | None = None,
    start: str | None = None,
    end: str | None = None,
    indicator_specs=None,
) -> MarketChartBuilder:
    return MarketChartBuilder.from_market_frame(
        market,
        timeframe=timeframe,
        start=start,
        end=end,
        indicator_specs=indicator_specs,
    )


def build_market_chart_from_file(
    path: str | Path,
    *,
    symbol: str | None = None,
    timeframe: str | None = None,
    target_timeframe: str | None = None,
    start: str | None = None,
    end: str | None = None,
    indicator_specs=None,
) -> MarketChartBuilder:
    return MarketChartBuilder.from_file(
        path,
        symbol=symbol,
        timeframe=timeframe,
        target_timeframe=target_timeframe,
        start=start,
        end=end,
        indicator_specs=indicator_specs,
    )


def render_market_chart(
    chart: MarketChartBuilder | Any,
    *,
    output_path: str | Path | None = None,
    title: str | None = None,
    theme: str = "dark",
    show: bool = False,
    volume_panel: bool = True,
    volatility_panel: bool = True,
    delta_panel: bool = False,
    show_legends: bool = False,
    dpi: int = 170,
):
    builder = chart if isinstance(chart, MarketChartBuilder) else MarketChartBuilder.from_market_frame(chart)
    renderer = MatplotlibChartRenderer()
    result = renderer.render(
        builder,
        output_path=output_path,
        title=title,
        theme=theme,
        show=show,
        volume_panel=volume_panel,
        volatility_panel=volatility_panel,
        delta_panel=delta_panel,
        show_legends=show_legends,
        dpi=dpi,
    )
    if output_path is not None:
        return Path(output_path)
    return result


def render_market_chart_from_file(
    path: str | Path,
    *,
    symbol: str | None = None,
    timeframe: str | None = None,
    target_timeframe: str | None = None,
    start: str | None = None,
    end: str | None = None,
    output_path: str | Path | None = None,
    title: str | None = None,
    theme: str = "dark",
    show: bool = False,
    volume_panel: bool = True,
    volatility_panel: bool = True,
    delta_panel: bool = False,
    show_legends: bool = False,
    dpi: int = 170,
    indicator_specs=None,
):
    builder = build_market_chart_from_file(
        path,
        symbol=symbol,
        timeframe=timeframe,
        target_timeframe=target_timeframe,
        start=start,
        end=end,
        indicator_specs=indicator_specs,
    )
    return render_market_chart(
        builder,
        output_path=output_path,
        title=title,
        theme=theme,
        show=show,
        volume_panel=volume_panel,
        volatility_panel=volatility_panel,
        delta_panel=delta_panel,
        show_legends=show_legends,
        dpi=dpi,
    )


def render_dashboard_config(path: str | Path, *, output_path: str | Path | None = None) -> str | Path:
    config = load_dashboard_config(path)
    source = config.source
    if source.kind == "quantos_backtest":
        run_dir = source.options["run_dir"]
        return render_backtest_run(run_dir, output_path=output_path, theme=config.theme)
    if source.kind == "quantos_trade":
        return render_trade(
            source.options["run_dir"],
            trade_id=str(source.options["trade_id"]),
            market_path=source.options["market_path"],
            output_path=output_path,
            theme=config.theme,
        )
    if source.kind == "quantos_run":
        artifacts = QuantOSArtifactAdapter().load_run(source.options["run_dir"])
        dashboard = build_run_dashboard(artifacts)
        context = RenderContext(theme=get_theme(config.theme))
        if output_path is None:
            return PlotlyRenderer().render(dashboard, context=context)
        return export_dashboard(dashboard, path=output_path, context=context)
    raise ConfigError(f"unsupported dashboard source kind: {source.kind}")


def render_open_positions_state(
    state: VisualStateStore,
    *,
    output_path: str | Path | None = None,
    theme: str = "dark",
) -> str | Path:
    dashboard = build_open_positions_dashboard(state)
    context = RenderContext(theme=get_theme(theme))
    if output_path is None:
        return PlotlyRenderer().render(dashboard, context=context)
    return export_dashboard(dashboard, path=output_path, context=context)


async def render_open_positions_from_bridge(
    *,
    bridge: Any,
    profile: str,
    output_path: str | Path | None = None,
    theme: str = "dark",
) -> str | Path:
    runtime = live_from_bridge(profile, bridge=bridge)
    state = await runtime.bootstrap()
    return render_open_positions_state(state, output_path=output_path, theme=theme)


def live_from_bridge(profile: str, *, bridge: Any | None = None) -> BridgeLiveRuntime:
    runtime = BridgeLiveRuntime(profile=profile)
    if bridge is not None:
        runtime.attach_bridge(bridge)
    return runtime


def create_live_dashboard_server(
    profile: str,
    *,
    bridge: Any | None = None,
    host: str = "127.0.0.1",
    port: int = 8765,
    poll_interval: float = 2.0,
    auto_open_browser: bool = True,
) -> LiveServer:
    resolved_bridge = bridge if bridge is not None else build_bridge_from_profile(profile)
    return LiveServer(
        profile=profile,
        bridge=resolved_bridge,
        host=host,
        port=port,
        poll_interval=poll_interval,
        auto_open_browser=auto_open_browser,
    )


def serve_live_dashboard(
    profile: str,
    *,
    bridge: Any | None = None,
    host: str = "127.0.0.1",
    port: int = 8765,
    poll_interval: float = 2.0,
    auto_open_browser: bool = True,
) -> LiveServer:
    server = create_live_dashboard_server(
        profile,
        bridge=bridge,
        host=host,
        port=port,
        poll_interval=poll_interval,
        auto_open_browser=auto_open_browser,
    )
    server.serve()
    return server
