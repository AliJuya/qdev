# Binance Trading Guide

This guide describes the current supported trading flows through `QuantBridge` with the Binance USD-M adapter.

## 1. Connect

```python
from qbridge.api import QuantBridge

bridge = QuantBridge.from_profile("binance_usdm_main")
await bridge.connect()
```

## 2. Open a long market position

```python
receipt = await bridge.open_long_market(
    symbol="ETHUSDT",
    quantity="0.010",
    strategy_id="trend_v1",
    signal_id="sig_001",
)
```

## 3. Open a short market position

```python
receipt = await bridge.open_short_market(
    symbol="ETHUSDT",
    quantity="0.010",
    strategy_id="trend_v1",
    signal_id="sig_002",
)
```

## 4. Place a long limit order

```python
receipt = await bridge.open_long_limit(
    symbol="ETHUSDT",
    quantity="0.014",
    price="1480.00",
)
```

## 5. Place a short limit order

```python
receipt = await bridge.open_short_limit(
    symbol="ETHUSDT",
    quantity="0.014",
    price="2600.00",
)
```

## 6. Replace a working limit order

```python
from qbridge.contracts.intents import ReplaceIntent

receipt = await bridge.replace(
    ReplaceIntent(
        account_id="main",
        venue="binance_usdm",
        symbol="ETHUSDT",
        client_order_id="YOUR_WORKING_LIMIT_ID",
        new_price="1460.00",
    )
)
```

Current rule:
- native replace is supported only for normal limit orders
- TP/SL protection updates are handled through cancel-and-recreate

## 7. Cancel a working order

```python
from qbridge.contracts.intents import CancelIntent

receipt = await bridge.cancel(
    CancelIntent(
        account_id="main",
        venue="binance_usdm",
        symbol="ETHUSDT",
        client_order_id="YOUR_ORDER_ID",
    )
)
```

## 8. Submit a market bracket

```python
from qbridge.contracts.intents import OrderIntent
from qbridge.contracts.protection import ProtectionGroup, StopLossLeg, TakeProfitLeg
from qbridge.core.enums import OrderType, PositionSide, Side

receipt = await bridge.submit_bracket(
    entry=OrderIntent(
        account_id="main",
        venue="binance_usdm",
        symbol="ETHUSDT",
        side=Side.BUY,
        order_type=OrderType.MARKET,
        quantity="0.010",
        position_side=PositionSide.LONG,
    ),
    protection=ProtectionGroup(
        stop_loss=StopLossLeg(trigger_price="1900.00"),
        take_profit=TakeProfitLeg(trigger_price="2300.00"),
    ),
)
```

Current safe rule:
- bracket submission currently supports market entry
- for limit entry, submit the entry first and attach protection after fill

## 9. Attach TP/SL to an existing long

```python
from qbridge.contracts.protection import ProtectionGroup, StopLossLeg, TakeProfitLeg
from qbridge.core.enums import PositionSide

protection = await bridge.attach_protection(
    symbol="ETHUSDT",
    position_side=PositionSide.LONG,
    quantity="0.010",
    protection=ProtectionGroup(
        stop_loss=StopLossLeg(trigger_price="1900.00"),
        take_profit=TakeProfitLeg(trigger_price="2300.00"),
    ),
)
```

If quantity is omitted, the bridge resolves it from the current open position for that symbol and side.

## 10. Attach TP/SL to an existing short

```python
protection = await bridge.attach_protection(
    symbol="ETHUSDT",
    position_side=PositionSide.SHORT,
    quantity="0.010",
    protection=ProtectionGroup(
        stop_loss=StopLossLeg(trigger_price="2300.00"),
        take_profit=TakeProfitLeg(trigger_price="1900.00"),
    ),
)
```

## 11. Update TP/SL

Use the client IDs returned from the previous protection attachment:

```python
from qbridge.contracts.protection import ProtectionGroup, StopLossLeg, TakeProfitLeg
from qbridge.core.enums import PositionSide

updated = await bridge.update_protection(
    symbol="ETHUSDT",
    position_side=PositionSide.LONG,
    quantity="0.010",
    existing_client_order_ids=(
        "OLD_STOP_ID",
        "OLD_TP_ID",
    ),
    protection=ProtectionGroup(
        stop_loss=StopLossLeg(trigger_price="1860.00"),
        take_profit=TakeProfitLeg(trigger_price="2375.00"),
    ),
)
```

Behavior:
- cancels the existing protection orders you specify
- submits the replacement protection orders

## 12. Cancel TP/SL only

```python
await bridge.cancel_protection(
    symbol="ETHUSDT",
    client_order_ids=("STOP_ID", "TP_ID"),
)
```

## 13. Cancel all working orders on a symbol

```python
await bridge.cancel_all_orders(symbol="ETHUSDT")
```

## 14. Cancel all working protection orders on a symbol

```python
await bridge.cancel_all_protection_orders(symbol="ETHUSDT")
```

## 15. Close an existing position

```python
from qbridge.contracts.intents import ClosePositionIntent
from qbridge.core.enums import PositionSide

receipt = await bridge.close_position(
    ClosePositionIntent(
        account_id="main",
        venue="binance_usdm",
        symbol="ETHUSDT",
        position_side=PositionSide.LONG,
    )
)
```

## 16. Read current trading state

```python
account_state = await bridge.get_account_state()
positions = await bridge.get_positions()
balances = await bridge.get_balances()
orders = await bridge.get_open_orders(symbol="ETHUSDT")
protection_orders = await bridge.get_open_protection_orders(symbol="ETHUSDT")
position_pnl = await bridge.get_position_pnl(symbol="ETHUSDT")
```

## 17. Set leverage

```python
await bridge.set_leverage(symbol="ETHUSDT", leverage=10)
```

## 18. Read account history

```python
order_history = await bridge.get_order_history(symbol="ETHUSDT")
trade_history = await bridge.get_trade_history(symbol="ETHUSDT")
income_history = await bridge.get_income_history(symbol="ETHUSDT")
realized_pnl = await bridge.get_realized_pnl_history(symbol="ETHUSDT")
position_history = await bridge.get_position_history(symbol="ETHUSDT")
```

Current Binance note:

- `get_order_history()` merges standard orders and conditional protection orders by default
- `get_position_history()` is derived from trade history because Binance does not expose a clean broker-neutral historical position API
- Binance requires `symbol` for order-history and trade-history queries
- Binance order-history and trade-history queries are limited to request windows shorter than 7 days
- Binance income history currently covers the last 3 months

## 19. Use the live explorer script

The repo now includes a read-only live explorer:

```powershell
py -3.14 scripts\live_binance_smoke.py commands
py -3.14 scripts\live_binance_smoke.py summary
py -3.14 scripts\live_binance_smoke.py account-state
py -3.14 scripts\live_binance_smoke.py open-orders --symbol ETHUSDT
py -3.14 scripts\live_binance_smoke.py order-history --symbol ETHUSDT --limit 20
py -3.14 scripts\live_binance_smoke.py trade-history --symbol ETHUSDT --limit 20
py -3.14 scripts\live_binance_smoke.py income-history --all-symbols --income-type REALIZED_PNL
```

Behavior:

- the script is read-only
- it loads `QuantBridge.from_profile("binance_usdm_main")` by default
- it prints normalized JSON output from the real bridge API
- for actual live order lifecycle tests, keep using `py -3.14 tests\live_binance_usdm.py`

## Transport note

`QuantBridge` keeps one Binance adapter.

Callers do not need to care whether Binance uses:
- normal order endpoints for market/limit orders
- conditional algo-order endpoints for TP/SL

The adapter owns that split. The public API remains one control surface.

