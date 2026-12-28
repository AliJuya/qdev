# Architecture

## Role

`QuantVisus` is the visual layer for the Quant stack. It consumes normalized contracts from upstream systems and renders dashboards, reports, and live monitoring views.

```text
data source -> normalized visual contract -> dashboard spec -> renderer -> output
```

## Ownership Boundaries

`QuantVisus` owns:

- display contracts
- dashboard specs
- visual state
- charts, tables, filters, and reports
- renderer backends
- reducer-driven live monitoring state

`QuantVisus` does not own:

- source-of-truth market data
- feature math or labels
- alpha decisions
- broker transport
- execution logic
- accounting truth

## Core Building Blocks

- `contracts/`
  immutable visual nouns
- `charts/`
  reusable chart-scene builder and static market-chart renderer surface
- `adapters/`
  upstream normalization boundaries
- `sources/`
  static, artifact, replay, and live inputs
- `state/`
  pure live-state reducers
- `components/`
  reusable renderable spec builders
- `dashboards/`
  composed dashboard builders
- `renderers/`
  output backends
- `plugins/`
  extension surface

## Current Slice

Implemented:

- static `QuantOS` run ingestion
- reusable builder-style market chart API with matplotlib PNG rendering
- market candle loading from files
- trade viewer
- backtest dashboard
- run dashboard
- Plotly-backed HTML rendering
- `QuantBridge` contract normalization
- live reducer/store scaffolding

Deferred:

- full web live runtime
- websocket/browser push
- `QuantResearch`, `QuantAbyss`, and `QuantMyth` adapters beyond stubs
- advanced dashboards from the target structure

