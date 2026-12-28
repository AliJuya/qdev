# Report Generation

Static reports follow this path:

```text
QuantOS run dir -> QuantOSArtifactAdapter -> DashboardSpec -> PlotlyRenderer -> HTML export
```

Current public API:

- `render_backtest_run()`
- `render_open_positions_from_bridge()`
- `render_trade()`
- `render_dashboard_config()`
- `create_live_dashboard_server()`
- `serve_live_dashboard()`

