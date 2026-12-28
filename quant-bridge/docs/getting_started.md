# QuantBridge Getting Started

This is the practical entry guide for using `QuantBridge` without reading the full codebase first.

## What QuantBridge Is

`QuantBridge` is the broker and exchange connectivity layer.

It gives the rest of the system one stable execution surface:

- submit orders
- cancel and replace orders
- close positions
- read balances, positions, and account state
- read order, trade, income, and position history
- consume normalized events

The rest of your trading stack should talk to `QuantBridge`, not directly to Binance, Bybit, OKX, or another broker API.

## What QuantBridge Is Not

`QuantBridge` does not decide:

- what to buy or sell
- when to enter
- how large a portfolio exposure should be
- what your accounting truth is

Those belong in `QuantOS` or other higher layers.

## The Two Main Ways To Use It

### 1. Through the public async API

Use this inside actual runtime code:

```python
from qbridge.api import QuantBridge

bridge = QuantBridge.from_profile("binance_usdm_main")
await bridge.connect()
```

### 2. Through the live explorer script

Use this from the terminal when you want to inspect live state quickly:

```powershell
py -3.14 scripts\live_binance_smoke.py summary
py -3.14 scripts\live_binance_smoke.py account-state
py -3.14 scripts\live_binance_smoke.py order-history --symbol ETHUSDT --limit 20
```

The live explorer is read-only.

## Construction

### From a profile

This is the preferred runtime path:

```python
from qbridge.api import QuantBridge

bridge = QuantBridge.from_profile("binance_usdm_main")
```

This resolves:

- adapter type
- venue
- account id
- credentials reference
- adapter options such as base URL

### Directly from a Binance secrets file

This is useful for quick local testing:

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

The bridge will also auto-connect in many read/write paths if needed, but explicit connect/disconnect is cleaner in real workflows.

## Core Read Methods

These are the main read surfaces:

- `get_account_state()`
- `get_balances()`
- `get_positions()`
- `get_open_orders(symbol=...)`
- `get_open_protection_orders(symbol=...)`
- `get_order_history(symbol=...)`
- `get_trade_history(symbol=...)`
- `get_income_history(...)`
- `get_realized_pnl_history(...)`
- `get_position_history(symbol=...)`
- `get_position_pnl(symbol=...)`
- `reconcile()`

### Current account snapshot

```python
account_state = await bridge.get_account_state()
```

This is the richest current-state read and should usually be your first choice when you want a live account overview.

It includes:

- account mode
- total wallet balance
- total margin balance
- total unrealized profit
- available balance
- per-asset margin state
- per-position state

### Balances

```python
balances = await bridge.get_balances()
```

Use this when you only need current asset balances.

### Positions

```python
positions = await bridge.get_positions()
```

Use this when you need current open and zero-quantity venue positions as normalized `PositionSnapshot` rows.

### Current position PnL

```python
position_pnl = await bridge.get_position_pnl(symbol="ETHUSDT")
```

This is a normalized current PnL projection from current positions.

### Order history

```python
orders = await bridge.get_order_history(
    symbol="ETHUSDT",
    limit=20,
    include_protection=True,
)
```

For Binance:

- standard orders come from `/fapi/v1/allOrders`
- protection orders come from `/fapi/v1/allAlgoOrders`
- `QuantBridge` merges them into one normalized result set

### Trade history

```python
trades = await bridge.get_trade_history(
    symbol="ETHUSDT",
    limit=20,
)
```

### Income history

```python
income = await bridge.get_income_history(
    symbol="ETHUSDT",
    income_type="FUNDING_FEE",
    limit=20,
)
```

### Realized PnL history

```python
realized = await bridge.get_realized_pnl_history(
    symbol="ETHUSDT",
    limit=20,
)
```

### Position history

```python
position_history = await bridge.get_position_history(
    symbol="ETHUSDT",
    limit=20,
)
```

Important current rule:

- for Binance, this is derived from trade history
- it is not a native Binance historical position endpoint

## Core Write Methods

These are the main execution controls:

- `submit(intent)`
- `cancel(intent)`
- `replace(intent)`
- `close_position(intent)`

And convenience methods:

- `buy_market(...)`
- `sell_market(...)`
- `buy_limit(...)`
- `sell_limit(...)`
- `open_long_market(...)`
- `open_short_market(...)`
- `open_long_limit(...)`
- `open_short_limit(...)`
- `submit_bracket(...)`
- `attach_protection(...)`
- `update_protection(...)`
- `cancel_protection(...)`
- `cancel_all_orders(symbol=...)`
- `cancel_all_protection_orders(symbol=...)`
- `set_leverage(symbol=..., leverage=...)`

For complete examples, use [binance_trading.md](binance_trading.md).

## Profiles

Profiles live under:

```text
configs/profiles/
```

Example:

```yaml
adapter: binance_usdm
venue: binance_usdm
broker: binance
account_id: main
credentials_ref: C:\path\to\binance_secrets.py
options:
  base_url: https://fapi.binance.com
```

See [config_profiles.md](config_profiles.md) for the full explanation.

## Live Commands You Will Actually Use

Inspect what the explorer supports:

```powershell
py -3.14 scripts\live_binance_smoke.py commands
```

Get a compact summary:

```powershell
py -3.14 scripts\live_binance_smoke.py summary
```

Inspect current account state:

```powershell
py -3.14 scripts\live_binance_smoke.py account-state
```

Inspect balances:

```powershell
py -3.14 scripts\live_binance_smoke.py balances
```

Inspect positions:

```powershell
py -3.14 scripts\live_binance_smoke.py positions
```

Inspect open orders:

```powershell
py -3.14 scripts\live_binance_smoke.py open-orders --symbol ETHUSDT
```

Inspect order history:

```powershell
py -3.14 scripts\live_binance_smoke.py order-history --symbol ETHUSDT --limit 20
```

Inspect trade history:

```powershell
py -3.14 scripts\live_binance_smoke.py trade-history --symbol ETHUSDT --limit 20
```

Inspect income history across all symbols:

```powershell
py -3.14 scripts\live_binance_smoke.py income-history --all-symbols --income-type REALIZED_PNL
```

## Live Testing

There are two different live paths:

### Read-only live exploration

```powershell
py -3.14 scripts\live_binance_smoke.py summary
```

### Real live order-lifecycle testing

```powershell
py -3.14 tests\live_binance_usdm.py
```

That harness places and cancels real orders.

## Current Binance Constraints

These matter in practice:

- order history requires `symbol`
- trade history requires `symbol`
- order-history and trade-history windows must be shorter than 7 days per request
- income history covers the last 3 months
- TP/SL transport uses Binance conditional algo-order endpoints internally

The bridge hides those details at the API level, but they still shape valid queries and workflows.

## If You Want To Add Another Broker

Read [adapter_authoring.md](adapter_authoring.md).

That document explains:

- the adapter protocol
- what must be normalized
- how profiles wire adapters into `QuantBridge`
- how to keep broker-specific payloads isolated

