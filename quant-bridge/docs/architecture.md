# QuantBridge Architecture

`QuantBridge` is the broker and exchange execution abstraction layer for the Quant stack.

This document explains the system boundary, the current implemented slice, and the rules that keep the architecture future-proof as more brokers are added.

## System Boundary

`QuantOS` and other higher layers produce broker-neutral intents.

`QuantBridge` then:

- validates and normalizes execution requests
- resolves venue/account configuration
- routes through a broker adapter
- normalizes current account and execution state
- exposes stable read and write contracts
- provides reconciliation hooks

What `QuantBridge` must not do:

- strategy logic
- alpha generation
- portfolio construction
- final accounting ownership

## Architectural Rule

The system must have one internal execution language and many replaceable adapters.

That means:

- callers use `QuantBridge`
- adapters hide broker-specific transport
- normalized contracts stay stable
- new venues are added behind the same public boundary

## Current Layering

```text
src/qbridge/core/        -> primitives, invariants, enums, ids, errors, time
src/qbridge/contracts/   -> broker-neutral versioned domain contracts
src/qbridge/adapters/    -> broker/exchange integration boundary
src/qbridge/api.py       -> public async facade
src/qbridge/sync/        -> sync wrapper over async facade
src/qbridge/config/      -> profile loading and schema
src/qbridge/security/    -> credentials and secret helpers
src/qbridge/events/      -> event bus, codec, journal primitives
src/qbridge/stores/      -> event-log and snapshot abstractions
src/qbridge/instruments/ -> symbol and precision normalization
```

## Core Invariants

These are hard architectural rules:

- contracts are versioned
- monetary values use exact `Decimal`, never `float`
- public API is async-first
- broker payloads do not leak above adapters
- event and state semantics are normalized
- unsupported broker features must not be silently faked

## Public API Boundary

The main runtime surface is [src/qbridge/api.py](../src/qbridge/api.py:1).

Current important operations:

- execution:
  - `submit`
  - `cancel`
  - `replace`
  - `close_position`
- account reads:
  - `get_account_state`
  - `get_balances`
  - `get_positions`
  - `get_position_pnl`
- order and history reads:
  - `get_open_orders`
  - `get_open_protection_orders`
  - `get_order_history`
  - `get_trade_history`
  - `get_income_history`
  - `get_realized_pnl_history`
  - `get_position_history`
- operational:
  - `reconcile`
  - `events`

Convenience helpers exist on top of this stable surface for common Binance trading flows.

## Contract Model

The durable language lives under `src/qbridge/contracts/`.

Current major contract families:

- intents
- orders
- fills
- balances
- positions
- account state
- order history
- trade history
- position history
- income history
- reconciliation
- events
- capabilities

These contracts are what future adapters must conform to.

## Adapter Boundary

The adapter runtime contract is defined in:

- [src/qbridge/adapters/protocol.py](../src/qbridge/adapters/protocol.py:1)
- [src/qbridge/adapters/base.py](../src/qbridge/adapters/base.py:1)

This boundary forces each adapter to expose normalized methods for:

- order submission and lifecycle
- current balances and positions
- current account snapshot
- open orders
- order, trade, and income history
- reconciliation
- instrument loading
- capabilities
- event streaming

This is the main architectural defense against broker leakage.

## Current Binance Implementation

The most complete current adapter is Binance USD-M:

- [src/qbridge/adapters/binance/adapter.py](../src/qbridge/adapters/binance/adapter.py:1)
- [src/qbridge/adapters/binance/client.py](../src/qbridge/adapters/binance/client.py:1)
- [src/qbridge/adapters/binance/mapper.py](../src/qbridge/adapters/binance/mapper.py:1)

Current supported slice:

- market and limit orders
- native limit-order replace
- cancel and close-position flows
- long and short helpers
- TP/SL attachment
- TP/SL update through cancel-and-recreate
- market-entry bracket workflow
- leverage changes
- current account snapshot
- balances, positions, current open orders
- order, trade, income, realized-PnL, and derived position history
- read-only live explorer CLI
- live trading harness

## Current Binance Transport Reality

The public `QuantBridge` API stays stable, but the Binance adapter internally handles venue-specific splits.

Examples:

- market/limit orders use the normal order path
- TP/SL protection uses Binance conditional algo-order endpoints
- position history is derived from trade history rather than pulled from a native broker-neutral historical position API

These are adapter details, not public API contracts.

## Profiles And Wiring

Profiles live under `configs/profiles/` and are loaded by [src/qbridge/config/loader.py](../src/qbridge/config/loader.py:1).

`QuantBridge.from_profile()` is the construction boundary that decides which adapter to build.

Right now the implemented construction path is Binance-focused, but the pattern is intentionally general:

- profile selects adapter
- profile carries account and credential references
- bridge facade constructs the adapter
- caller gets the same `QuantBridge` surface

See [config_profiles.md](config_profiles.md).

## Documentation Entry Path

Use these docs in this order:

1. [Getting Started](getting_started.md)
2. [API Reference](api_reference.md)
3. [Binance Trading Guide](binance_trading.md)
4. [Config Profiles](config_profiles.md)
5. [Adapter Authoring](adapter_authoring.md)

## What Is Still Not Finished

This is not yet the full long-term architecture.

Major intentionally unfinished areas:

- workflow engine as a deeper replaceable subsystem
- persistent execution state and restart recovery
- richer reconciliation engine
- websocket/user-stream event normalization
- more venue adapters
- stronger operational alerts and metrics

The current shape is still valid because the public contracts and adapter boundary are already strong enough to extend without rewrite.

