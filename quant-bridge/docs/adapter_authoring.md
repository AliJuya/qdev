# Adapter Authoring

This guide explains how to add a new broker or exchange adapter without breaking the public `QuantBridge` contract.

## The Rule

The rest of the system must speak one internal language.

Adapters are translators.

That means:

- strategies do not know broker APIs
- `QuantOS` does not know broker payload formats
- broker-specific transport and error details stay inside adapters

## Where Adapters Fit

`QuantBridge` owns the stable public surface.

Adapters sit behind it:

```text
QuantOS -> QuantBridge API -> BrokerAdapter -> venue-specific transport
```

The public bridge contract must stay stable even when:

- a new broker is added
- a broker endpoint changes
- one venue supports a feature natively and another does not

## Current Adapter Boundary

The runtime contract is defined in:

- [src/qbridge/adapters/protocol.py](../src/qbridge/adapters/protocol.py:1)
- [src/qbridge/adapters/base.py](../src/qbridge/adapters/base.py:1)

Every serious adapter must provide:

- `connect()`
- `disconnect()`
- `submit_order()`
- `cancel_order()`
- `replace_order()`
- `fetch_open_orders()`
- `fetch_positions()`
- `fetch_balances()`
- `fetch_account_state()`
- `fetch_order_history()`
- `fetch_trade_history()`
- `fetch_income_history()`
- `reconcile()`
- `load_instruments()`
- `capabilities()`
- `stream_events()`

## What Must Be Normalized

An adapter must translate raw venue payloads into broker-neutral contracts under `src/qbridge/contracts/`.

Current important contract groups:

- `orders.py`
- `positions.py`
- `balances.py`
- `account_state.py`
- `order_history.py`
- `trade_history.py`
- `position_history.py`
- `income.py`
- `events.py`
- `capabilities.py`

If a raw venue field cannot fit directly into the stable contract, keep it inside adapter mapping logic or explicit adapter metadata. Do not leak it upward.

## Recommended Folder Shape

Follow the current Binance shape:

```text
src/qbridge/adapters/<broker>/
  adapter.py
  client.py
  mapper.py
  capabilities.py
  errors.py
  instruments.py
```

Meaning:

- `adapter.py`: runtime adapter implementation
- `client.py`: thin transport wrapper
- `mapper.py`: payload normalization layer
- `capabilities.py`: declared venue capabilities
- `errors.py`: broker error mapping
- `instruments.py`: venue instrument/filter translation

## How To Build A New Adapter

### 1. Start from the public contract, not the broker API

Before writing transport code, map the new venue to existing contracts:

- how will current balances map?
- how will positions map?
- how will order history map?
- does the venue expose income/funding/fee history?
- how will order replace work?
- how will TP/SL work?

### 2. Implement a thin client

The client should only do:

- signing
- request transport
- response decode
- raw endpoint wrappers

It should not contain bridge semantics.

### 3. Implement mapper functions

The mapper is where raw broker payloads become:

- `OrderState`
- `AccountStateSnapshot`
- `TradeHistoryEntry`
- `IncomeRecord`

This is the layer that keeps the system clean.

### 4. Implement the adapter runtime

`adapter.py` should:

- call the client
- use mapper functions
- enforce capability rules
- publish normalized events
- keep instrument and mode caches when needed

### 5. Define capabilities honestly

Do not fake support.

If the venue:

- supports a feature natively, mark it native
- can be emulated safely later, leave room for workflow support
- cannot support it safely, reject it

The adapter should not silently pretend all venues behave the same.

## Current Binance Example

The reference implementation is:

- [src/qbridge/adapters/binance/adapter.py](../src/qbridge/adapters/binance/adapter.py:1)
- [src/qbridge/adapters/binance/client.py](../src/qbridge/adapters/binance/client.py:1)
- [src/qbridge/adapters/binance/mapper.py](../src/qbridge/adapters/binance/mapper.py:1)

It demonstrates:

- profile-based construction
- instrument cache loading
- hedge-mode awareness
- precision validation
- standard-order and conditional-order transport split
- account-state and history normalization

## Wiring A New Adapter Into `QuantBridge`

Adding the adapter package is not enough.

You must also wire construction into:

- [src/qbridge/api.py](../src/qbridge/api.py:1)

Current `from_profile()` logic chooses Binance by inspecting `profile.adapter`.

A new adapter requires:

1. profile shape for that broker
2. adapter constructor
3. `from_profile()` wiring
4. documentation
5. tests

## Profiles And Construction

Profiles are explained in [config_profiles.md](config_profiles.md).

For a new adapter, define:

- `adapter`
- `venue`
- `broker`
- `account_id`
- `credentials_ref`
- any adapter-specific `options`

Then make `QuantBridge.from_profile()` construct the new adapter when that `adapter` key is selected.

## History Surfaces

New adapters should aim to provide:

- current account state
- current balances
- current positions
- open orders
- order history
- trade history
- income or ledger history

If a venue lacks a native historical position API, follow the current Binance rule:

- derive normalized position history from trade history
- document that fact explicitly

Do not pretend it is native if it is not.

## Event Streaming

`stream_events()` must expose normalized `BridgeEvent` values, not raw websocket payloads.

If event streaming is not implemented yet for a new adapter, be explicit in docs and keep read-path correctness separate from stream completeness.

## Error Handling

Map raw venue errors into `src/qbridge/core/errors.py` compatible exceptions.

The rest of the stack should not parse raw broker error payloads to decide behavior.

## Conformance Tests

At minimum, new adapters should satisfy:

- [tests/conformance/test_adapter_contract.py](../tests/conformance/test_adapter_contract.py:1)

And should add broker-specific tests for:

- mapper normalization
- precision handling
- history normalization
- no broker payload leakage

## Things Not To Do

- do not expose raw broker clients as the public API
- do not return raw exchange payloads from `QuantBridge`
- do not couple strategy logic into adapters
- do not put normalization logic in the public facade if it belongs in the mapper
- do not silently emulate unsupported features

## Recommended Build Sequence For A New Broker

1. define profile and credentials shape
2. implement client
3. implement instrument/filter normalization
4. implement current-state reads
5. implement order submission/cancel/replace
6. implement history reads
7. implement event streaming
8. add docs and tests

That sequence keeps the adapter useful early without eroding the contract boundary.

