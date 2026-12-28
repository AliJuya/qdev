# QuantBridge API Reference

## Construction

Create a bridge from a profile:

```python
from qbridge.api import QuantBridge

bridge = QuantBridge.from_profile("binance_usdm_main")
```

Create a bridge directly from a Binance secrets file:

```python
from qbridge.api import QuantBridge

bridge = QuantBridge.from_binance_secrets_file(
    account_id="main",
    path=r"C:\path\to\binance_secrets.py",
)
```

## Lifecycle

```python
await bridge.connect()
await bridge.disconnect()
```

## Core async methods

- `await bridge.submit(intent)`
- `await bridge.cancel(intent)`
- `await bridge.replace(intent)`
- `await bridge.close_position(intent)`
- `await bridge.get_account_state(account_id=None)`
- `await bridge.get_positions(account_id=None)`
- `await bridge.get_balances(account_id=None)`
- `await bridge.get_open_orders(account_id=None, symbol=None)`
- `await bridge.get_order_history(symbol=..., account_id=None, start_time=None, end_time=None, limit=100, include_protection=True)`
- `await bridge.get_trade_history(symbol=..., account_id=None, start_time=None, end_time=None, limit=100, from_id=None)`
- `await bridge.get_income_history(account_id=None, symbol=None, income_type=None, start_time=None, end_time=None, limit=100, page=None)`
- `await bridge.get_realized_pnl_history(account_id=None, symbol=None, start_time=None, end_time=None, limit=100, page=None)`
- `await bridge.get_position_history(symbol=..., account_id=None, start_time=None, end_time=None, limit=100, from_id=None)`
- `await bridge.get_position_pnl(account_id=None, symbol=None)`
- `await bridge.get_open_protection_orders(symbol=None)`
- `await bridge.reconcile(account_id=None)`
- `bridge.events()`

## Convenience trading methods

- `await bridge.buy_market(...)`
- `await bridge.sell_market(...)`
- `await bridge.buy_limit(...)`
- `await bridge.sell_limit(...)`
- `await bridge.open_long_market(...)`
- `await bridge.open_short_market(...)`
- `await bridge.open_long_limit(...)`
- `await bridge.open_short_limit(...)`
- `await bridge.submit_bracket(entry=..., protection=...)`
- `await bridge.attach_protection(...)`
- `await bridge.update_protection(...)`
- `await bridge.cancel_protection(...)`
- `await bridge.cancel_all_orders(symbol=...)`
- `await bridge.cancel_all_protection_orders(symbol=...)`
- `await bridge.set_leverage(symbol=..., leverage=...)`

## Return types

- Plain order submissions return `SubmissionReceipt`
- Protection attachment and protection replacement return `ProtectionSubmissionReceipt`
- Bracket submission returns `BracketSubmissionReceipt`

## Account state and history

`get_account_state()` returns the current normalized account snapshot:

- account mode
- total wallet balance
- total margin balance
- total unrealized profit
- available balance
- per-asset margin state
- per-position state

`get_order_history()` returns normalized order-history entries across standard and conditional protection orders when `include_protection=True`.

`get_trade_history()` returns normalized fills/trades for one symbol.

`get_income_history()` returns normalized income ledger records such as `REALIZED_PNL`, `COMMISSION`, and `FUNDING_FEE`.

`get_realized_pnl_history()` is a convenience filter over `get_income_history(income_type="REALIZED_PNL")`.

`get_position_history()` is a broker-neutral position-change view derived from trade history. For Binance, this is not a native historical position endpoint; it is compiled from trade history so the contract stays consistent across adapters.

`get_position_pnl()` returns the current unrealized/realized PnL view derived from current positions.

## Current Binance behavior

The bridge hides Binance transport details from the caller:

- market and limit orders use the normal order path
- TP/SL and trailing-stop protection orders use Binance's conditional algo-order path
- protection updates are implemented as cancel-and-recreate
- account state uses `/fapi/v3/account`
- order history uses `/fapi/v1/allOrders` plus `/fapi/v1/allAlgoOrders`
- trade history uses `/fapi/v1/userTrades`
- income history uses `/fapi/v1/income`

Important Binance constraint:

- Binance requires `symbol` for order history and trade history queries
- Binance order history and trade history queries are restricted to windows of less than 7 days per request
- Binance income history currently covers the last 3 months
- `QuantBridge` keeps the public contract broker-neutral, but the current Binance adapter enforces that venue rule at the adapter boundary

That transport split is internal to the adapter and does not change the public `QuantBridge` API.

## Live explorer script

For interactive read-only inspection without writing async snippets, use:

```powershell
py -3.14 scripts\live_binance_smoke.py commands
py -3.14 scripts\live_binance_smoke.py summary
py -3.14 scripts\live_binance_smoke.py account-state
py -3.14 scripts\live_binance_smoke.py order-history --symbol ETHUSDT --limit 20
```

The script calls the same public `QuantBridge` methods documented above and prints normalized JSON.

