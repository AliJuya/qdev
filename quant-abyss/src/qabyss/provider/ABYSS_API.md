# AbyssAPI

This document describes the current Python read API exposed by `qabyss.provider.abyss_api.AbyssAPI`.

Current scope:
- local metadata access
- universe access
- manifest access
- generic dataset scans and reads
- dataset coverage access
- local kline Parquet reads
- multi-symbol local kline reads
- local aggTrade Parquet reads
- multi-symbol local aggTrade reads
- 24h gainer snapshot/history views
- ranked day/snapshot exports

Current non-scope:
- write/update operations through the API
- write/update orchestration through the API

Update:
- `output="arrow"` is available through the generic read path
- currently migrated datasets are `klines` and `agg_trades`

## Import And Initialize

```python
from pathlib import Path
from qabyss import AbyssAPI, DataRequest

api = AbyssAPI(
    data_root=Path("data"),
    exchange="binance",
    market="usdm_futures",
)
```

Notes:
- `data_root` should point to the root that contains `binance/usdm_futures/...`
- `market` is normalized internally
- current storage target is `binance/usdm_futures`

## Timestamp Rules

Market data timestamps are UTC epoch milliseconds:
- `open_time`
- `close_time`
- `latest_data_timestamp`
- `onboardDate`
- `deliveryDate`

Metadata freshness fields are UTC ISO timestamps:
- `metadata_last_updated_at_utc`
- `data_state_last_updated_at_utc`

For `read_klines(...)`:
- `start` is inclusive
- `end` is exclusive
- `timestamp_mode="datetime"` returns UTC-aware pandas datetimes
- `timestamp_mode="ms"` returns raw epoch milliseconds

For gainer views:
- ranking is based on rolling 24h change
- the engine reads `requested_start - 24h` through `requested_end`
- only rows inside the requested interval are returned
- the returned timestamps are still UTC

For ranked exports:
- exports are derived research outputs, not canonical SSOT data
- they should be written outside `data/...`, for example under `exports/...`
- day exports rank symbols by one anchor timestamp, defaulting to the last bar of the requested UTC day

## API Surface

### `AbyssAPI(...)`

```python
AbyssAPI(
    data_root: Path | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
)
```

Creates a local read client.

### `scan(...)`

```python
api.scan(request: DataRequest | None = None, /, **kwargs) -> DataScanResult
```

The new generic entry point for dataset scans.

You can pass either:
- a `DataRequest`
- keyword arguments that are converted into a `DataRequest`

Example:

```python
scan = api.scan(
    dataset="klines",
    symbols=["BTCUSDT", "ETHUSDT"],
    interval="1m",
    start="2025-01-01T00:00:00Z",
    end="2025-01-01T01:00:00Z",
    columns=["open_time", "close"],
)
```

Current first-milestone support:
- engine: `arrow`
- migrated datasets:
  - `klines`
  - `agg_trades`
- collection outputs:
  - `scan.collect("pandas")`
  - `scan.collect("arrow")`

### `read(...)`

```python
api.read(request: DataRequest | None = None, /, **kwargs)
```

Generic convenience method over `scan(...).collect(...)`.

Example with keywords:

```python
df = api.read(
    dataset="klines",
    symbols=["BTCUSDT", "ETHUSDT"],
    interval="5m",
    start="2025-01-01",
    end="2025-02-01",
    columns=["open_time", "close"],
    output="pandas",
)
```

Example with a request object:

```python
request = DataRequest.from_inputs(
    dataset="klines",
    symbols=["BTCUSDT", "ETHUSDT"],
    interval="5m",
    start="2025-01-01",
    end="2025-02-01",
    columns=["open_time", "close"],
    output="arrow",
)
table = api.read(request)
```

Current behavior:
- single-symbol reads omit `symbol` by default
- multi-symbol reads add `symbol` automatically
- `read_klines(...)`, `read_klines_many(...)`, `read_agg_trades(...)`, and `read_agg_trades_many(...)` remain convenience wrappers over this path

### `list_symbols()`

```python
api.list_symbols() -> list[str]
```

Returns all local symbol folders under the selected market root.

Example:

```python
symbols = api.list_symbols()
```

### `manifest_entries()`

```python
api.manifest_entries() -> list[MonthlyArchiveManifestEntry]
```

Returns parsed rows from the local monthly raw-download manifest.

Useful for:
- download auditing
- checksum review
- storage coverage inspection

### `exchange_symbols()`

```python
api.exchange_symbols() -> list[dict[str, object]]
```

Returns the latest normalized `exchangeInfo` symbol list from local storage.

Each item includes fields like:
- `symbol`
- `status`
- `contractType`
- `baseAsset`
- `quoteAsset`
- `marginAsset`
- `filters`
- `orderTypes`
- `timeInForce`

### `load_universe(universe_name)`

```python
api.load_universe(universe_name: str) -> dict[str, object]
```

Loads the full universe JSON document.

Typical names:
- `active_universe`
- `pending_universe`
- `settling_universe`
- `inactive_current_universe`
- `downloader_universe`
- `archive_universe`
- `removed_or_delisted_universe`
- `historical_download_universe`

Example:

```python
doc = api.load_universe("historical_download")
```

### `symbols_in_universe(universe_name)`

```python
api.symbols_in_universe(universe_name: str) -> list[str]
```

Returns only the symbol list for a universe.

Example:

```python
symbols = api.symbols_in_universe("historical_download")
```

### Convenience Universe Methods

```python
api.active_symbols() -> list[str]
api.downloader_symbols() -> list[str]
api.historical_download_symbols() -> list[str]
```

These are convenience wrappers over `symbols_in_universe(...)`.

### `coverage`

```python
api.coverage
```

First-class dataset coverage accessor.

Current methods:
- `api.coverage.summary(...)`
- `api.coverage.symbol(...)`
- `api.coverage.matrix(...)`
- `api.coverage.missing_months(...)`
- `api.coverage.assert_complete(...)`

This is the current research-facing surface for checking whether local data is present and complete enough for backtests or factor work.

### `symbol_metadata(symbol)`

```python
api.symbol_metadata(symbol: str) -> dict[str, object]
```

Returns the symbol-local metadata document stored at:

```text
data/binance/usdm_futures/<SYMBOL>/_meta/symbol.json
```

This is the full symbol record, including:
- identity
- contract details
- exchange filters
- current status
- universe memberships
- archive presence
- local data coverage
- local dataset state

Example:

```python
meta = api.symbol_metadata("ETHUSDT")
print(meta["current_status"])
print(meta["data_coverage"])
```

### `symbol_status(symbol)`

```python
api.symbol_status(symbol: str) -> dict[str, object]
```

Returns a compact operational status view derived from `symbol_metadata(...)`.

Includes:
- `symbol`
- `current_status`
- `is_active`
- `is_pending`
- `is_settling`
- `is_removed_or_delisted`
- `universe_memberships`
- metadata freshness
- `data_coverage`

Example:

```python
status = api.symbol_status("SOLUSDT")
```

### `latest_data_timestamp(symbol, dataset="klines", interval=None)`

```python
api.latest_data_timestamp(
    symbol: str,
    *,
    dataset: str = "klines",
    interval: str | None = None,
) -> int | None
```

Returns the latest local data timestamp from symbol metadata.

Current behavior:
- this is metadata-backed
- current practical use is `dataset="klines"`
- returns epoch milliseconds in UTC

Example:

```python
ts = api.latest_data_timestamp("ETHUSDT", dataset="klines", interval="1m")
```

### `coverage.summary(...)`

```python
api.coverage.summary(
    *,
    dataset: str,
    interval: str | None = None,
    symbols: str | list[str] | None = None,
    universe: str | None = None,
    start: object | None = None,
    end: object | None = None,
) -> dict[str, object]
```

Returns an aggregate coverage summary for a symbol set.

Current output includes:
- `symbols_requested`
- `symbols_with_data`
- `symbols_without_data`
- `total_months_present`
- `total_rows`
- `coverage_ratio_min`
- `coverage_ratio_mean`
- `coverage_ratio_max`
- `complete_symbols`

Notes:
- for fixed-interval kline reads with `start` and `end`, coverage ratios are computed from actual bar timestamps
- for non-fixed datasets like `agg_trades`, ratio fields are currently `None`

Example:

```python
summary = api.coverage.summary(
    dataset="klines",
    interval="1m",
    universe="historical_download",
    start="2025-01-01T00:00:00Z",
    end="2025-02-01T00:00:00Z",
)
```

### `coverage.symbol(...)`

```python
api.coverage.symbol(
    symbol: str,
    *,
    dataset: str,
    interval: str | None = None,
    start: object | None = None,
    end: object | None = None,
) -> dict[str, object]
```

Returns detailed coverage information for one symbol.

Current output includes:
- `months_present`
- `missing_months`
- `first_month`
- `last_month`
- `time_min`
- `time_max`
- `total_rows`
- `expected_rows`
- `actual_rows`
- `duplicate_rows`
- `off_grid_rows`
- `missing_rows`
- `coverage_ratio`
- `is_complete`

Notes:
- `expected_rows`, `coverage_ratio`, and `is_complete` are currently exact only for fixed-interval kline datasets
- for `agg_trades`, this method still reports presence and row counts, but not a completeness ratio

Example:

```python
payload = api.coverage.symbol(
    "ETHUSDT",
    dataset="klines",
    interval="5m",
    start="2025-01-01T00:00:00Z",
    end="2025-01-08T00:00:00Z",
)
```

### `coverage.matrix(...)`

```python
api.coverage.matrix(
    *,
    dataset: str,
    interval: str | None = None,
    symbols: str | list[str] | None = None,
    universe: str | None = None,
    start: object | None = None,
    end: object | None = None,
) -> pandas.DataFrame
```

Returns one coverage row per symbol.

This is the easiest way to screen a universe before a backtest.

Example:

```python
matrix = api.coverage.matrix(
    dataset="klines",
    interval="1m",
    universe="historical_download",
    start="2024-01-01T00:00:00Z",
    end="2025-01-01T00:00:00Z",
)
```

### `coverage.missing_months(...)`

```python
api.coverage.missing_months(
    symbol: str,
    *,
    dataset: str,
    interval: str | None = None,
    start: object | None = None,
    end: object | None = None,
) -> list[str]
```

Returns missing local months as `YYYY-MM`.

Example:

```python
missing = api.coverage.missing_months(
    "ETHUSDT",
    dataset="klines",
    interval="1m",
    start="2024-01-01",
    end="2024-06-01",
)
```

### `coverage.assert_complete(...)`

```python
api.coverage.assert_complete(
    *,
    dataset: str,
    interval: str,
    symbols: str | list[str] | None = None,
    universe: str | None = None,
    start,
    end,
    min_ratio: float = 1.0,
) -> pandas.DataFrame
```

Validates a fixed-interval range and raises `DataValidationError` if any symbol is incomplete.

Current checks for kline-style fixed intervals:
- missing rows
- duplicate timestamps
- off-grid timestamps
- ratio below `min_ratio`

Example:

```python
api.coverage.assert_complete(
    dataset="klines",
    interval="1m",
    symbols=["BTCUSDT", "ETHUSDT"],
    start="2024-01-01T00:00:00Z",
    end="2025-01-01T00:00:00Z",
    min_ratio=0.999,
)
```

### `available_klines_months(symbol, interval)`

```python
api.available_klines_months(symbol: str, interval: str) -> list[str]
```

Returns local monthly Parquet coverage for klines as `YYYY-MM`.

Example:

```python
months = api.available_klines_months("ETHUSDT", "1m")
```

### `available_agg_trades_months(symbol)`

```python
api.available_agg_trades_months(symbol: str) -> list[str]
```

Returns local monthly Parquet coverage for aggregated trades as `YYYY-MM`.

Example:

```python
months = api.available_agg_trades_months("ETHUSDT")
```

### `read_klines(...)`

```python
api.read_klines(
    symbol: str,
    interval: str,
    *,
    start: object | None = None,
    end: object | None = None,
    columns: tuple[str, ...] | list[str] | None = None,
    timestamp_mode: str = "datetime",
    numeric_mode: str = "float64",
) -> pandas.DataFrame
```

This is the first serious research-facing read method.

Current implementation note:
- this delegates to the generic `api.read(...)` path with `dataset="klines"`

It:
- reads monthly local Parquet files
- selects only months that overlap the requested range
- filters rows by `open_time`
- decodes scaled numeric storage using Parquet footer metadata
- returns a pandas DataFrame

Supported `columns`:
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

Supported `timestamp_mode`:
- `datetime`
- `ms`

Supported `numeric_mode`:
- `float64`
- `decimal`
- `scaled_int`

#### Default Read

```python
df = api.read_klines(
    "ETHUSDT",
    "1m",
    start="2020-01-01T00:00:00Z",
    end="2020-01-02T00:00:00Z",
)
```

Default output:
- UTC-aware pandas datetimes
- decoded numeric columns as `float64`

#### Read Only A Few Columns

```python
df = api.read_klines(
    "ETHUSDT",
    "1m",
    start="2020-01-01",
    end="2020-01-08",
    columns=["open_time", "open", "high", "low", "close", "volume"],
)
```

#### Raw Millisecond Timestamps

```python
df = api.read_klines(
    "ETHUSDT",
    "1m",
    start="2020-01-01",
    end="2020-02-01",
    timestamp_mode="ms",
)
```

#### Exact Decimal Read

```python
df = api.read_klines(
    "ETHUSDT",
    "1m",
    start="2020-01-01",
    end="2020-01-02",
    numeric_mode="decimal",
)
```

Notes:
- decimal mode returns Python `Decimal` objects
- this is exact, but slower and heavier than `float64`

#### Scaled Integer Read

```python
df = api.read_klines(
    "ETHUSDT",
    "1m",
    start="2020-01-01",
    end="2020-01-02",
    numeric_mode="scaled_int",
    timestamp_mode="ms",
)
```

Notes:
- numeric columns remain scaled integers
- scales are exposed through `df.attrs["qabyss"]["scales"]`
- this is useful for exact internal work or custom decode paths

#### DataFrame Metadata

Every `read_klines(...)` DataFrame includes:

```python
df.attrs["qabyss"]
```

Current contents:
- `exchange`
- `market`
- `symbol`
- `dataset`
- `interval`
- `timestamp_mode`
- `numeric_mode`
- `start_ms`
- `end_ms`
- `scales`

Example:

```python
info = df.attrs["qabyss"]
print(info["scales"])
```

### `read_klines_many(...)`

```python
api.read_klines_many(
    symbols: list[str],
    interval: str,
    *,
    start: object | None = None,
    end: object | None = None,
    columns: tuple[str, ...] | list[str] | None = None,
    timestamp_mode: str = "datetime",
    numeric_mode: str = "float64",
) -> pandas.DataFrame
```

Reads local Parquet for many symbols and returns one combined DataFrame with a `symbol` column.

Current implementation note:
- this delegates to the generic `api.read(...)` path with `dataset="klines"`

Current behavior:
- normalizes symbols to uppercase
- deduplicates repeated symbol inputs
- sorts output by `open_time`, then `symbol`
- uses the same timestamp and numeric modes as `read_klines(...)`

Important note for `numeric_mode="scaled_int"`:
- scales can differ by symbol
- symbol-specific scales are exposed in `df.attrs["qabyss"]["symbol_scales"]`

Example:

```python
df = api.read_klines_many(
    ["BTCUSDT", "ETHUSDT", "SOLUSDT"],
    "1m",
    start="2025-01-01T00:00:00Z",
    end="2025-01-01T01:00:00Z",
    columns=["open_time", "close", "volume"],
)
```

### `read_agg_trades(...)`

```python
api.read_agg_trades(
    symbol: str,
    *,
    start: object | None = None,
    end: object | None = None,
    columns: tuple[str, ...] | list[str] | None = None,
    timestamp_mode: str = "datetime",
    numeric_mode: str = "float64",
) -> pandas.DataFrame
```

Research-facing aggregated-trade read method.

Current implementation note:
- this delegates to the generic `api.read(...)` path with `dataset="agg_trades"`

It:
- reads monthly local Parquet files
- selects only months that overlap the requested range
- filters rows by `transact_time`
- decodes scaled numeric storage using Parquet footer metadata
- returns a pandas DataFrame

Supported `columns`:
- `agg_trade_id`
- `price`
- `quantity`
- `first_trade_id`
- `last_trade_id`
- `transact_time`
- `is_buyer_maker`

Supported `timestamp_mode`:
- `datetime`
- `ms`

Supported `numeric_mode`:
- `float64`
- `decimal`
- `scaled_int`

#### Default Read

```python
df = api.read_agg_trades(
    "ETHUSDT",
    start="2024-01-01T00:00:00Z",
    end="2024-01-01T00:01:00Z",
)
```

#### Read Only A Few Columns

```python
df = api.read_agg_trades(
    "ETHUSDT",
    start="2024-01-01",
    end="2024-01-02",
    columns=["transact_time", "price", "quantity", "is_buyer_maker"],
)
```

#### Scaled Integer Read

```python
df = api.read_agg_trades(
    "ETHUSDT",
    start="2024-01-01",
    end="2024-01-02",
    numeric_mode="scaled_int",
    timestamp_mode="ms",
)
```

Every `read_agg_trades(...)` DataFrame includes:

```python
df.attrs["qabyss"]
```

Current contents:
- `exchange`
- `market`
- `symbol`
- `dataset`
- `interval`
- `timestamp_mode`
- `numeric_mode`
- `start_ms`
- `end_ms`
- `scales`

### `read_agg_trades_many(...)`

```python
api.read_agg_trades_many(
    symbols: list[str],
    *,
    start: object | None = None,
    end: object | None = None,
    columns: tuple[str, ...] | list[str] | None = None,
    timestamp_mode: str = "datetime",
    numeric_mode: str = "float64",
) -> pandas.DataFrame
```

Reads local Parquet for many symbols and returns one combined DataFrame with a `symbol` column.

Current implementation note:
- this delegates to the generic `api.read(...)` path with `dataset="agg_trades"`

Current behavior:
- normalizes symbols to uppercase
- deduplicates repeated symbol inputs
- sorts output by `transact_time`, then `symbol`
- uses the same timestamp and numeric modes as `read_agg_trades(...)`

Important note for `numeric_mode="scaled_int"`:
- scales can differ by symbol
- symbol-specific scales are exposed in `df.attrs["qabyss"]["symbol_scales"]`

Example:

```python
df = api.read_agg_trades_many(
    ["BTCUSDT", "ETHUSDT", "SOLUSDT"],
    start="2025-01-01T00:00:00Z",
    end="2025-01-01T01:00:00Z",
    columns=["transact_time", "price", "quantity"],
)
```

### `gainer_snapshot(...)`

```python
api.gainer_snapshot(
    *,
    timestamp,
    universe: str = "historical_download",
    symbols: list[str] | None = None,
    interval: str = "1m",
    top_n: int | None = None,
    min_coverage_ratio: float = 0.98,
) -> pandas.DataFrame
```

Returns one ranked cross-section of symbols at a single timestamp.

Current behavior:
- reads a 24h warmup window before the requested timestamp
- ranks symbols by 24h percentage change
- keeps only the requested timestamp in the output
- returns one row per symbol that had enough 24h coverage

Returned derived columns include:
- `close_24h_ago`
- `close_now`
- `price_change_24h`
- `price_change_pct_24h`
- `high_24h`
- `low_24h`
- `volume_24h`
- `quote_volume_24h`
- `trade_count_24h`
- `bars_seen_24h`
- `has_full_24h_window`
- `range_pct_24h`
- `taker_buy_ratio_24h`
- `gainer_rank`

Example:

```python
snap = api.gainer_snapshot(
    timestamp="2025-01-10T12:00:00Z",
    universe="historical_download",
    top_n=20,
)
```

### `gainer_history(...)`

```python
api.gainer_history(
    *,
    start,
    end,
    universe: str = "historical_download",
    symbols: list[str] | None = None,
    interval: str = "1m",
    top_n: int | None = None,
    min_coverage_ratio: float = 0.98,
) -> pandas.DataFrame
```

Returns ranked kline rows across a requested interval.

Current behavior:
- reads `start - 24h` through `end`
- computes rolling 24h gainer features per symbol
- ranks symbols at each `open_time`
- returns only rows inside `[start, end)`
- internally processes longer requests in daily chunks with 24h warmup overlap

Example:

```python
ranked = api.gainer_history(
    start="2025-01-10T00:00:00Z",
    end="2025-01-11T00:00:00Z",
    universe="historical_download",
    top_n=50,
)
```

Typical useful columns:
- `open_time`
- `symbol`
- `close`
- `price_change_pct_24h`
- `quote_volume_24h`
- `taker_buy_ratio_24h`
- `gainer_rank`

### `export_ranked_day(...)`

```python
api.export_ranked_day(
    *,
    date,
    output_dir: Path | str,
    universe: str = "historical_download",
    symbols: list[str] | None = None,
    interval: str = "1m",
    top_n: int | None = None,
    min_coverage_ratio: float = 0.98,
    output_format: str = "parquet",
    columns: tuple[str, ...] | list[str] | None = None,
    timestamp_mode: str = "datetime",
    numeric_mode: str = "float64",
    anchor_timestamp = None,
    overwrite: bool = False,
) -> RankedExportResult
```

Writes one file per ranked symbol for a single UTC day of bars.

Current behavior:
- ranks symbols by 24h gainer rank at one anchor timestamp
- default anchor is the final bar of the requested UTC day
- reads the requested day of bars for the ranked symbols
- writes files like `001_BTCUSDT.parquet`
- also writes:
  - `_ranking.parquet` or `_ranking.csv`
  - `_manifest.json`

Each exported day file currently includes:
- the requested kline columns
- `symbol`
- `rank_timestamp`
- `gainer_rank`
- `rank_price_change_pct_24h`

Overwrite behavior:
- `overwrite=False` requires an empty output directory
- `overwrite=True` clears the chosen output directory before writing the new export set

Example:

```python
result = api.export_ranked_day(
    date="2025-01-10",
    output_dir="exports/gainers/2025-01-10/5m",
    universe="historical_download",
    interval="5m",
    top_n=50,
)
```

### `export_ranked_snapshot(...)`

```python
api.export_ranked_snapshot(
    *,
    timestamp,
    output_dir: Path | str,
    universe: str = "historical_download",
    symbols: list[str] | None = None,
    interval: str = "1m",
    top_n: int | None = None,
    min_coverage_ratio: float = 0.98,
    output_format: str = "parquet",
    overwrite: bool = False,
) -> RankedExportResult
```

Writes one file per ranked symbol for a single ranked snapshot timestamp.

Current behavior:
- computes one gainer snapshot cross-section
- writes one per-symbol file named by rank
- writes `_ranking.<format>` and `_manifest.json` beside the per-symbol files

Example:

```python
result = api.export_ranked_snapshot(
    timestamp="2025-01-10T12:00:00Z",
    output_dir="exports/gainers/snapshot_2025-01-10_1200z",
    interval="1m",
    top_n=20,
)
```

### `locate_raw_month(...)`

```python
api.locate_raw_month(
    symbol: str,
    dataset: str,
    year: int,
    month: int,
    interval: str | None = None,
) -> Path
```

Returns the expected local raw ZIP path for a monthly archive.

Example:

```python
path = api.locate_raw_month("ETHUSDT", "klines", 2022, 1, interval="1m")
```

### `locate_klines_month(symbol, interval, year, month)`

```python
api.locate_klines_month(symbol: str, interval: str, year: int, month: int) -> Path
```

Returns the expected local monthly kline Parquet path.

Example:

```python
path = api.locate_klines_month("ETHUSDT", "1m", 2022, 1)
```

### `locate_agg_trades_month(symbol, year, month)`

```python
api.locate_agg_trades_month(symbol: str, year: int, month: int) -> Path
```

Returns the expected local monthly aggTrade Parquet path.

Example:

```python
path = api.locate_agg_trades_month("ETHUSDT", 2024, 1)
```

## Practical Patterns

### Get A Symbol Status Quickly

```python
api.symbol_status("SOLUSDT")
```

### Get All Current Research Symbols

```python
symbols = api.historical_download_symbols()
```

### Load Many Symbols At Once

```python
df = api.read_klines_many(
    ["BTCUSDT", "ETHUSDT"],
    "1m",
    start="2025-01-01T00:00:00Z",
    end="2025-01-01T01:00:00Z",
)
```

### Load Many AggTrades At Once

```python
df = api.read_agg_trades_many(
    ["BTCUSDT", "ETHUSDT"],
    start="2025-01-01T00:00:00Z",
    end="2025-01-01T01:00:00Z",
)
```

### Load One Day Of ETHUSDT 1m Bars

```python
df = api.read_klines(
    "ETHUSDT",
    "1m",
    start="2022-01-01T00:00:00Z",
    end="2022-01-02T00:00:00Z",
)
```

### Resample In Pandas

```python
df = api.read_klines(
    "ETHUSDT",
    "1m",
    start="2022-01-01",
    end="2022-02-01",
)
df = df.set_index("open_time")
ohlc = df[["open", "high", "low", "close"]].resample("1H").agg(
    {"open": "first", "high": "max", "low": "min", "close": "last"}
)
```

### Replay Gainers For A Single Timestamp

```python
snap = api.gainer_snapshot(
    timestamp="2025-01-10T12:00:00Z",
    universe="historical_download",
    top_n=20,
)
```

### Replay Ranked Bars Across A Day

```python
ranked = api.gainer_history(
    start="2025-01-10T00:00:00Z",
    end="2025-01-11T00:00:00Z",
    universe="historical_download",
    top_n=50,
)
```

### Export One Day Of Ranked 5m Files

```python
result = api.export_ranked_day(
    date="2025-01-10",
    output_dir="exports/gainers/2025-01-10/5m",
    interval="5m",
    top_n=20,
)
print(result.manifest_path)
```

### Export One Ranked Snapshot As CSV Files

```python
result = api.export_ranked_snapshot(
    timestamp="2025-01-10T12:00:00Z",
    output_dir="exports/gainers/snapshot_csv",
    interval="1m",
    output_format="csv",
    top_n=20,
)
```

## Error Expectations

Typical failure cases:
- requesting a symbol with no local metadata
- requesting klines for a symbol/interval with no local Parquet months
- unsupported `timestamp_mode`
- unsupported `numeric_mode`
- unsupported column names
- invalid time range where `start >= end`

Current empty-read behavior:
- `read_klines(...)` returns an empty DataFrame with the requested schema
- `read_agg_trades(...)` returns an empty DataFrame with the requested schema
- it does not raise just because no local months matched

## Current Limitations

The current API is intentionally narrow.

Still missing:
- exchange-aware joins across datasets
- full coverage/report/repair APIs
- write/update orchestration through the API

## Recommended Next Extensions

Best next additions:
- coverage APIs
- event-window APIs
- symbol/date coverage reporting
