# Data Contract

## Purpose

`qmyth` computes on a strict normalized in-memory frame boundary. It does not define a second storage system.

## Boundary Object

The canonical boundary is `FeatureFrame`, which wraps:

- `data: pandas.DataFrame`
- `contract: FrameContract`
- `context: FeatureContext`

## Supported Dataset Names

- `klines`
- `agg_trades`

## Shared Rules

Every valid `FeatureFrame` guarantees:

- explicit `symbol` column
- explicit dataset time column
- uppercase symbol normalization
- stable sorting by symbol and dataset time
- duplicate `(symbol, time)` keys rejected
- frame attrs preserved and extended with `qmyth` metadata

## Kline Contract

Required columns:

- `open_time`
- `open`
- `high`
- `low`
- `close`
- `volume`

Optional supported columns:

- `close_time`
- `quote_volume`
- `count`
- `taker_buy_volume`
- `taker_buy_quote_volume`
- `ignore`

Primary time column:

- `open_time`

Uniqueness rule:

- no duplicate `(symbol, open_time)`

## Agg-Trade Contract

Required columns:

- `transact_time`
- `price`
- `quantity`
- `is_buyer_maker`

Optional supported columns:

- `agg_trade_id`
- `first_trade_id`
- `last_trade_id`

Primary time column:

- `transact_time`

Uniqueness rule:

- no duplicate `(symbol, transact_time)`

## Metadata

Important attrs:

- `df.attrs["qabyss"]`: original source metadata when data comes from `qabyss`
- `df.attrs["qmyth"]`: normalized contract and context metadata attached by `qmyth`

## Leakage and Warmup Discipline

Feature definitions are expected to describe:

- required input columns
- output columns
- warmup bars
- lookahead bars

Core rule:

- anything declared as a causal feature must not declare positive lookahead

The detailed public contract remains documented in [QMYTH_API.md](../QMYTH_API.md).
