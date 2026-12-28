# QuantMyth API

This document describes the current Python API exposed by `qmyth`.

Current scope:
- strict in-memory data contracts for `klines` and `agg_trades`
- `qabyss` ingestion adapter
- high-level read-and-coerce API
- direct frame coercion for manual DataFrames
- feature-spec primitives for warmup and leakage discipline
- batch feature, label, state, and recipe modules

Current non-scope:
- storage writes
- downloader orchestration
- exchange execution
- model training orchestration

## Package Role

`qmyth` is not the storage system.

`qabyss` remains the local source of truth for:
- local datasets
- metadata
- coverage inspection
- generic reads

`qmyth` sits one layer above that and provides:
- one normalized frame boundary
- reusable feature kernels
- higher-level recipe builders
- label generation
- explicit causality and warmup metadata

## Import And Initialize

### High-level API

```python
from qmyth import QuantMythAPI

api = QuantMythAPI.from_abyss(
    data_root="data",
    exchange="binance",
    market="usdm_futures",
    qabyss_repo="../quant-abyss",
)
```

This is the main entry point when you want:
- data reads from `qabyss`
- automatic coercion into `FeatureFrame`
- one object for research workflows

### Direct Frame Coercion

```python
from qmyth import FeatureContext, coerce_feature_frame

frame = coerce_feature_frame(
    raw_df,
    dataset="klines",
    context=FeatureContext(
        dataset="klines",
        source="manual",
        symbol="BTCUSDT",
        interval="1m",
    ),
)
```

Use this when the data is already loaded and you only want the normalized `qmyth` boundary.

## Core Concepts

### `FeatureFrame`

`FeatureFrame` is the normalized in-memory boundary object used by `qmyth`.

It wraps:
- `data: pandas.DataFrame`
- `contract: FrameContract`
- `context: FeatureContext`

Important properties and methods:
- `frame.dataset`
- `frame.time_column`
- `frame.symbols`
- `frame.is_panel`
- `frame.require_columns(...)`
- `frame.to_pandas(copy=False)`
- `frame.with_data(...)`

### `FrameContract`

`FrameContract` freezes the dataset-specific shape:
- dataset name
- time column
- required columns
- optional columns
- symbol column
- sort columns

### `FeatureContext`

`FeatureContext` carries ingestion and source metadata such as:
- dataset
- source
- exchange
- market
- interval
- symbol
- timestamp mode
- numeric mode
- start/end bounds
- original attrs

### `FeatureSpec`

`FeatureSpec` is the declarative contract for a feature or label definition.

It includes:
- `name`
- `dataset`
- `mode`
- `role`
- `input_columns`
- `output_columns`
- `parameters`
- `warmup`
- `leakage`
- `description`
- `tags`

### `WarmupSpec`

`WarmupSpec(bars=...)` declares the amount of historical context a computation needs before its outputs become fully valid.

### `LeakageSpec`

`LeakageSpec(lookahead_bars=...)` declares forward dependence.

Rule:
- anything with role `feature` cannot declare positive lookahead

This is enforced by `assert_causal_feature(...)`.

## Dataset Contracts

Two dataset names are currently supported:
- `klines`
- `agg_trades`

### Kline Contract

Required columns:
- `open_time`
- `open`
- `high`
- `low`
- `close`
- `volume`

Optional source columns:
- `close_time`
- `quote_volume`
- `count`
- `taker_buy_volume`
- `taker_buy_quote_volume`
- `ignore`

Frame columns:
- all of the above
- `symbol`

Time column:
- `open_time`

Sort key:
- `symbol`
- `open_time`

### Agg-Trade Contract

Required columns:
- `transact_time`
- `price`
- `quantity`
- `is_buyer_maker`

Optional source columns:
- `agg_trade_id`
- `first_trade_id`
- `last_trade_id`

Frame columns:
- all of the above
- `symbol`

Time column:
- `transact_time`

Sort key:
- `symbol`
- `transact_time`

## Timestamp And Symbol Rules

`QuantMyth` enforces these normalization rules:

- `symbol` must exist explicitly
- symbols are normalized to uppercase
- timestamps must be either:
  - UTC-aware pandas datetimes, or
  - integer epoch milliseconds
- tz-naive datetimes are rejected
- rows are sorted by dataset key
- duplicate dataset keys are rejected

Key uniqueness rules:
- `klines`: no duplicate `(symbol, open_time)`
- `agg_trades`: no duplicate `(symbol, transact_time)`

## API Surface

### `QuantMythAPI(...)`

```python
QuantMythAPI(frame_source: AbyssFrameSource | None = None)
```

Creates a high-level API wrapper.

### `QuantMythAPI.from_abyss(...)`

```python
QuantMythAPI.from_abyss(
    abyss_api: object | None = None,
    *,
    data_root: str | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
    qabyss_repo: str | None = None,
) -> QuantMythAPI
```

Creates a `QuantMythAPI` backed by `AbyssFrameSource`.

Behavior:
- uses an existing `AbyssAPI` instance if provided
- otherwise builds one
- if `qabyss` is not importable, tries sibling repo discovery or the explicit `qabyss_repo` path

### `QuantMythAPI.coerce(...)`

```python
api.coerce(
    data: pandas.DataFrame,
    *,
    dataset: Literal["klines", "agg_trades"],
    context: FeatureContext | None = None,
) -> FeatureFrame
```

Normalizes a raw DataFrame into a `FeatureFrame`.

### `QuantMythAPI.read_klines(...)`

```python
api.read_klines(
    symbols: str | Sequence[str],
    interval: str,
    *,
    start: object | None = None,
    end: object | None = None,
    columns: Sequence[str] | None = None,
) -> FeatureFrame
```

Reads kline data through `qabyss` and returns a normalized `FeatureFrame`.

Current behavior:
- delegates to `AbyssFrameSource.read_klines(...)`
- defaults to the full kline source column set if `columns` is omitted
- preserves all kline columns needed by flow, location, volatility, and trend features

### `QuantMythAPI.read_agg_trades(...)`

```python
api.read_agg_trades(
    symbols: str | Sequence[str],
    *,
    start: object | None = None,
    end: object | None = None,
    columns: Sequence[str] | None = None,
) -> FeatureFrame
```

Reads aggregated trades through `qabyss` and returns a normalized `FeatureFrame`.

### `AbyssFrameSource(...)`

```python
AbyssFrameSource(
    abyss_api: object | None = None,
    *,
    data_root: str | Path | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
    qabyss_repo: str | Path | None = None,
)
```

Adapter responsible for:
- constructing or using a `qabyss` client
- calling `AbyssAPI.read(...)`
- forcing `include_symbol_column=True`
- coercing the result into a `FeatureFrame`

### `AbyssFrameSource.read_klines(...)`

```python
source.read_klines(
    *,
    symbols: str | Sequence[str],
    interval: str,
    start: object | None = None,
    end: object | None = None,
    columns: Sequence[str] | None = None,
    timestamp_mode: str = "datetime",
    numeric_mode: str = "float64",
) -> FeatureFrame
```

This is the lowest-level kline ingestion path currently exposed by `QuantMyth`.

Notes:
- `columns=None` means full kline source columns
- `timestamp_mode` and `numeric_mode` are passed through to `qabyss`
- the adapter reads via `engine="arrow"` and `output="pandas"`

### `AbyssFrameSource.read_agg_trades(...)`

```python
source.read_agg_trades(
    *,
    symbols: str | Sequence[str],
    start: object | None = None,
    end: object | None = None,
    columns: Sequence[str] | None = None,
    timestamp_mode: str = "datetime",
    numeric_mode: str = "float64",
) -> FeatureFrame
```

Agg-trade ingestion path with the same normalization rules.

### `AbyssFrameSource.coerce(...)`

```python
source.coerce(frame, *, dataset: str) -> FeatureFrame
```

Builds a `FeatureFrame` from an already-loaded frame while preserving `qabyss` attrs as context.

### `FeatureFrame.from_pandas(...)`

```python
FeatureFrame.from_pandas(
    frame: pandas.DataFrame,
    *,
    dataset: Literal["klines", "agg_trades"],
    context: FeatureContext | None = None,
) -> FeatureFrame
```

Direct constructor for a normalized frame.

### `coerce_feature_frame(...)`

```python
coerce_feature_frame(
    data: pandas.DataFrame,
    *,
    dataset: Literal["klines", "agg_trades"],
    context: FeatureContext | None = None,
) -> FeatureFrame
```

Convenience wrapper over `FeatureFrame.from_pandas(...)`.

### `get_contract(...)`

```python
get_contract(dataset: Literal["klines", "agg_trades"]) -> FrameContract
```

Returns the frozen contract object for the requested dataset.

## Practical Patterns

### Read From QuantAbyss And Build A Recipe Frame

```python
from qmyth import QuantMythAPI
from qmyth.frames.feature_frame import build_core_feature_frame

api = QuantMythAPI.from_abyss(data_root="data", qabyss_repo="../quant-abyss")

bars = api.read_klines(
    ["BTCUSDT", "ETHUSDT", "SOLUSDT"],
    "1m",
    start="2025-01-01T00:00:00Z",
    end="2025-01-01T06:00:00Z",
)

core = build_core_feature_frame(bars)
```

### Use The Full Rally Stack

```python
from qmyth.frames.a_true_frame import build_a_true_frame

frame = build_a_true_frame(bars)
```

Current recipe builders:
- `build_core_feature_frame(...)`
- `build_continuation_features(...)`
- `build_anchor_features(...)`
- `build_rally_candidate_frame(...)`
- `build_a_true_frame(...)`

### Compute Labels Separately

```python
from qmyth.labels.future_return import future_return

y = future_return(
    bars,
    horizon=30,
    mode="simple",
    normalize="atr",
)
```

Labels are intentionally separate from feature recipes.

### Work Directly With Manual Frames

```python
from qmyth import FeatureContext, coerce_feature_frame
from qmyth.trend.scoring import rally_imminence_score

bars = coerce_feature_frame(
    raw_df,
    dataset="klines",
    context=FeatureContext(
        dataset="klines",
        source="manual",
        symbol="BTCUSDT",
        interval="1m",
    ),
)

score = rally_imminence_score(bars)
```

## Feature Families

`QuantMyth` is organized by family rather than by one flat namespace.

Current families:
- `qmyth.indicators`
- `qmyth.path`
- `qmyth.regression`
- `qmyth.volatility`
- `qmyth.candles`
- `qmyth.flow`
- `qmyth.trend`
- `qmyth.location`
- `qmyth.morphology`
- `qmyth.cross_section`
- `qmyth.state`
- `qmyth.labels`
- `qmyth.frames`

Representative examples:
- indicators: `ema`, `sma`, `atr`, `vwap`
- flow: `taker_features`, `pressure_features`, `participation_features`
- trend: `ema_structure`, `hold_metrics`, `cleanliness_metrics`, `rally_imminence_score`, `ignition_score`
- labels: `future_return`, `future_efficiency_ratio`, `future_drawdown`, `time_to_future_peak`
- state: `local_linear_trend`, `OnlineMeanVariance`

## Metadata And Attrs

If a frame comes from `qabyss`, the adapter preserves:

```python
df.attrs["qabyss"]
```

`qmyth` adds:

```python
df.attrs["qmyth"]
```

Current `qmyth` attrs include:
- contract metadata
- normalized context metadata

This is important for:
- reproducibility
- debugging
- verifying source interval and dataset assumptions

## Error Expectations

Typical contract failures:
- unsupported dataset name
- missing required columns
- missing `symbol`
- missing symbol values
- tz-naive time columns
- duplicate `(symbol,time)` keys
- non-DataFrame inputs passed where a DataFrame is required

Typical environment failures:
- `qabyss` cannot be imported
- `quant-abyss` repo path is not available

Relevant exceptions:
- `DataContractError`
- `LeakageError`
- `WarmupError`
- `DependencyUnavailableError`

## Current Limitations

Current limitations are deliberate:

- the package is contract-first, not registry-heavy yet
- `klines` have broader feature coverage than `agg_trades`
- some composite trend, location, and morphology modules are still first-pass research heuristics
- there is no formal execution planner or feature registry layer yet

## Recommended Usage Discipline

For reliable research workflows:

1. keep `qabyss` as the only storage authority
2. ingest through `QuantMythAPI` or `AbyssFrameSource`
3. preserve full kline columns unless you are sure you do not need them
4. treat labels as a separate stage from features
5. run cross-sectional logic only where symbol-to-symbol comparison is intended
6. avoid setting timestamps in the index until after feature generation

## Recommended Next Extensions

Best next additions:
- richer feature registries and manifests
- stronger agg-trade-native feature coverage
- formal recipe/version metadata
- more explicit cross-sectional pipeline helpers
- deeper warmup and leakage validation in recipe builders
