# Data Contract

## Storage Root

The default storage root is repo-local `data/`. Runtime path resolution is centralized in `src/qabyss/utils/paths.py`.

Current documented defaults:

- exchange: `binance`
- market: `usdm_futures`

## High-Level Layout

```text
data/
  binance/
    usdm_futures/
      _manifest/
      _exchange_info/
        raw/
        normalized/
      _universe/
        snapshots/
      <SYMBOL>/
        _meta/
          snapshots/
        klines/
          <interval>/
            raw/
            raw_daily/<year>/<month>/
            extracted/
            extracted_daily/<year>/<month>/
            parquet/<year>/<month>.parquet
        aggTrades/
          raw/
          raw_daily/<year>/<month>/
          extracted/
          extracted_daily/<year>/<month>/
          parquet/<year>/<month>.parquet
```

## Versioned Metadata vs Generated Data

Current repository reality:

- exchange-info JSON snapshots under `_exchange_info/` are versioned
- universe JSON snapshots under `_universe/` are versioned
- raw archives, extracted CSV files, parquet data, and research outputs are generated runtime artifacts

This documentation pass does not change that policy. The longer-term rationale for versioning those JSON snapshots should be clarified in a later architecture pass.

## Dataset Registry

The dataset registry currently recognizes:

- `klines`
- `agg_trades`
- `trades`
- `book_ticker`
- `funding_rate`

Important distinction:

- `klines` and `agg_trades` are the fully implemented local Arrow read paths
- `trades`, `book_ticker`, and `funding_rate` are registered names but do not yet have equivalent read/materialization support documented as production-ready

## Supported Read Contracts

### `klines`

- interval required: yes
- time column: `open_time`
- primary key: `open_time`
- default columns:
  - `open_time`
  - `open`
  - `high`
  - `low`
  - `close`
  - `volume`
  - `close_time`
  - `quote_volume`
  - `count`
  - `taker_buy_volume`
  - `taker_buy_quote_volume`
  - `ignore`

### `agg_trades`

- interval required: no
- time column: `transact_time`
- primary key: `agg_trade_id`
- default columns:
  - `agg_trade_id`
  - `price`
  - `quantity`
  - `first_trade_id`
  - `last_trade_id`
  - `transact_time`
  - `is_buyer_maker`

## Request Contract

Local reads are normalized through `qabyss.core.request.DataRequest`.

Fields:

- `dataset`
- `symbols`
- `start`
- `end`
- `interval`
- `columns`
- `engine`
- `output`
- `numeric_mode`
- `timestamp_mode`
- `include_symbol_column`

Current supported request values:

- engine: `arrow`
- output: `pandas` or `arrow`
- numeric modes: `float64`, `decimal`, `scaled_int`
- timestamp modes: `datetime`, `ms`

Symbols are normalized to uppercase and deduplicated.

## Output Semantics

- `output="pandas"` collects Arrow results into a DataFrame
- `output="arrow"` returns the raw Arrow table
- `timestamp_mode="datetime"` produces UTC timestamps where supported
- `timestamp_mode="ms"` preserves integer millisecond timestamps
- `numeric_mode="scaled_int"` preserves integer-encoded numeric storage when available

## Coverage Contract

Coverage analysis is currently implemented for:

- `klines`
- `agg_trades`

For `klines`, the coverage API can reason about expected row counts, duplicates, off-grid rows, missing rows, and completeness over a requested time range.

## Research Outputs

Research workflows currently write generated artifacts under `research/outputs/`. Those outputs are not treated as durable source-of-truth files and are excluded from Graphify.
