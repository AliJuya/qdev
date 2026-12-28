# QuantBridge Integration

`QuantVisus` integrates with `QuantBridge`, not with venue SDKs.

Allowed calls:

- `get_account_state()`
- `get_positions()`
- `get_open_orders()`
- `get_trade_history()`
- `events()`

Current working open-positions path:

```text
QuantBridge.from_profile("binance_usdm_main")
    -> BridgeSource.initial_snapshot()
    -> QuantBridgeAdapter.map_position()
    -> build_open_positions_dashboard()
    -> PlotlyRenderer / HTML export
```

Example:

```python
import asyncio

from qbridge.api import QuantBridge
from qvisus.api import render_open_positions_from_bridge

bridge = QuantBridge.from_profile("binance_usdm_main")

async def main() -> None:
    await bridge.connect()
    await render_open_positions_from_bridge(
        bridge=bridge,
        profile="binance_usdm_main",
        output_path="open_positions.html",
    )
    await bridge.disconnect()

asyncio.run(main())
```

The `qvisus.adapters.bridge.QuantBridgeAdapter` maps those normalized outputs into `QuantVisus` display contracts.

Current live page path:

```text
python -m apps.qvisus_live.main binance_usdm_main
    -> QuantBridge.from_profile(..., root=<QuantBridge repo>)
    -> BridgeSource.initial_snapshot()
    -> periodic QuantBridge polling
    -> SSE stream to browser
    -> auto-open http://127.0.0.1:<port>/
```

Forbidden above adapters:

- venue-native payloads
- API keys
- transport-only fields
- raw response dumps

