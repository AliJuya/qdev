# quant-visus

`quant-visus` is the visualization, dashboards, diagnostics, reports, and live monitoring layer in `qdev/`.

It consumes normalized contracts from sibling repos. It does not own source-of-truth data, alpha, execution, or broker logic.

It owns:

- visual contracts and dashboard specs
- reusable market-chart construction and rendering
- static artifact visualization
- bridge-backed live visual state and server surfaces
- panel, overlay, and component builders
- export/report rendering

It does not own:

- market-data truth
- feature computation
- alpha decisions
- broker adapters
- source artifact mutation

This repo is a parity-first migration from the old `QuantVisus` repo into a clean standalone `src/` layout. The rule for this pass is to preserve the working visual surface first, then refactor deeper only after parity is stable.

## Public Surface

The import surface remains:

```python
from qvisus import render_backtest_run, render_trade, render_market_chart
from qvisus import MarketChartBuilder, IndicatorSpec, IndicatorType, MarkType
```

The main high-level facade is still `qvisus.api`.

## Repository Shape

```text
quant-visus/
  src/qvisus/          # runtime package
  apps/                # thin manual entrypoints
  configs/             # dashboard and theme configs
  docs/                # durable docs
  tests/               # contract, adapter, reducer, and renderer tests
```

## Install

```powershell
cd C:\vscodedev\qdev\quant-visus
py -3.14 -m pip install -e .[dev]
```

## Quickstart

Run the suite:

```powershell
py -3.14 -m pytest -q
```

Render a backtest dashboard from a QuantOS run directory:

```python
from qvisus.api import render_backtest_run

render_backtest_run("C:/path/to/run_dir", output_path="backtest_dashboard.html")
```

Render one trade with an explicit market candle file:

```python
from qvisus.api import render_trade

render_trade(
    "C:/path/to/run_dir",
    trade_id="T-001",
    market_path="C:/path/to/candles.csv",
    output_path="trade_view.html",
)
```

Build and render a reusable market chart scene:

```python
from qvisus import (
    IndicatorSpec,
    IndicatorType,
    MarkType,
    build_market_chart_from_file,
    render_market_chart,
)

builder = build_market_chart_from_file(
    "C:/path/to/candles.csv",
    symbol="BTCUSDT",
    timeframe="5m",
)
builder.add_indicator(IndicatorSpec(type=IndicatorType.EMA, period=20, color="#f59e0b"))
builder.add_mark("2026-01-01T00:05:00Z", mark_type=MarkType.BAR_LABEL, text="Entry", color="#2563eb")

render_market_chart(builder, output_path="market_chart.png", theme="dark")
```

Run the live dashboard app from the repo root:

```powershell
py -3.14 -m apps.qvisus_live.main binance_usdm_main
```

## Documentation

See:

- [PROJECT_MAP.md](PROJECT_MAP.md)
- [HANDOFF.md](HANDOFF.md)
- [docs/architecture.md](docs/architecture.md)
- [docs/visual_contracts.md](docs/visual_contracts.md)
- [docs/report_generation.md](docs/report_generation.md)
- [docs/live_dashboard_protocol.md](docs/live_dashboard_protocol.md)
- [docs/quantbridge_integration.md](docs/quantbridge_integration.md)
- [docs/runbook.md](docs/runbook.md)
