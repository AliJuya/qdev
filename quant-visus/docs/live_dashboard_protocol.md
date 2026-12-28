# Live Dashboard Protocol

The live architecture is reducer-first:

```text
QuantBridge events/snapshots
    -> BridgeSource
    -> LiveStateReducer
    -> VisualStateStore
    -> DashboardSpec
    -> WebRenderer
```

Current implementation status:

- `BridgeSource` exists
- `LiveStateReducer` exists
- `VisualStateStore` exists
- local HTTP live server exists
- browser updates are delivered with server-sent events
- browser auto-open is supported from the CLI entrypoint

Current transport reality:

- `QuantBridge` exposes normalized read APIs today.
- The live page refreshes via periodic `QuantBridge` polling.
- Updates are streamed from the Python backend to the browser over SSE.

Run command:

```powershell
python -m apps.qvisus_live.main binance_usdm_main
```

