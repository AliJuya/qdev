# API

## Main Entry Point

The main public Python API is `qabyss.provider.abyss_api.AbyssAPI`.

```python
from qabyss import AbyssAPI

api = AbyssAPI()
```

Constructor parameters:

- `data_root: Path | None = None`
- `exchange: str = "binance"`
- `market: str = "usdm_futures"`

The instance also exposes `api.coverage`, which is a `CoverageAPI`.

For a stable top-level alias, the repo also exposes:

```python
from qabyss.api import Abyss

api = Abyss()
```

## Catalog and Universe Methods

- `list_symbols()`
- `manifest_entries()`
- `exchange_symbols()`
- `load_universe(universe_name)`
- `symbols_in_universe(universe_name)`
- `active_symbols()`
- `downloader_symbols()`
- `historical_download_symbols()`
- `symbol_metadata(symbol)`
- `symbol_status(symbol)`
- `latest_data_timestamp(symbol, dataset="klines", interval=None)`

These methods expose local metadata state and do not hit a remote exchange directly.

## Read Methods

### Generic

- `scan(request=None, /, **kwargs)`
- `read(request=None, /, **kwargs)`

The generic methods accept either a `DataRequest` or keyword arguments that are converted into one.

Common request keywords:

- `dataset`
- `symbols`
- `start`
- `end`
- `interval`
- `columns`
- `output`
- `numeric_mode`
- `timestamp_mode`
- `include_symbol_column`

### Dataset-Specific Helpers

- `read_klines(symbol, interval, ...)`
- `read_klines_many(symbols, interval, ...)`
- `read_agg_trades(symbol, ...)`
- `read_agg_trades_many(symbols, ...)`

Example:

```python
frame = api.read_klines(
    "BTCUSDT",
    "1m",
    start="2026-04-01T00:00:00Z",
    end="2026-04-02T00:00:00Z",
    columns=("open_time", "open", "high", "low", "close", "volume"),
)
```

## Coverage API

`api.coverage` exposes:

- `summary(...)`
- `symbol(...)`
- `matrix(...)`
- `missing_months(...)`
- `assert_complete(...)`

Typical uses:

```python
summary = api.coverage.summary(
    dataset="klines",
    interval="1m",
    universe="historical_download",
    start="2026-04-01T00:00:00Z",
    end="2026-04-02T00:00:00Z",
)

frame = api.coverage.assert_complete(
    dataset="klines",
    interval="1m",
    universe="historical_download",
    start="2026-04-01T00:00:00Z",
    end="2026-04-02T00:00:00Z",
    min_ratio=1.0,
)
```

For `klines`, completeness checks include missing rows, duplicates, off-grid timestamps, and coverage ratios. For unsupported datasets, coverage should be treated as unavailable unless explicitly implemented.

## Gainer Methods

- `gainer_snapshot(...)`
- `gainer_history(...)`

These compose the local read surface and ranking logic for top movers over the configured interval and universe.

## Ranked Export Methods

- `export_ranked_day(...)`
- `export_ranked_snapshot(...)`

These create ranked outputs and manifests in a chosen output directory using provider specs defined in `qabyss.provider.specs`.

Example:

```python
result = api.export_ranked_day(
    date="2026-04-16",
    output_dir="exports/ranked_2026_04_16",
    universe="historical_download",
    interval="1m",
    top_n=50,
    min_coverage_ratio=0.98,
    output_format="parquet",
)
```

## Location Helpers

- `locate_raw_month(symbol, dataset, year, month, interval=None)`
- `locate_klines_month(symbol, interval, year, month)`
- `locate_agg_trades_month(symbol, year, month)`

These return local filesystem paths and are useful for tooling, inspection, and repair workflows.

## Optional Contract Adapter

If the sibling `quant-syntheke` repo is installed in the same environment, `AbyssAPI` also exposes:

- `symbol_metadata_contract(symbol)`
- `universe_membership_contracts(symbol)`
- `read_klines_contracts(symbol, interval, ...)`
- `read_klines_many_contracts(symbols, interval, ...)`

These are explicit adapter methods. They do not replace the dataframe/Arrow surface.

## Supporting Types

Key supporting types used by the API surface:

- `qabyss.core.request.DataRequest`
- `qabyss.core.result.DataScanResult`
- `qabyss.provider.specs.KlineReadSpec`
- `qabyss.provider.specs.RankSpec`
- `qabyss.provider.specs.ExportOutputSpec`
- `qabyss.provider.specs.RankedDayExportSpec`
- `qabyss.provider.specs.RankedSnapshotExportSpec`

## Notes

- The package already contains a local file at `qabyss/provider/ABYSS_API.md`.
- This repo-level API document is the durable onboarding reference added in this pass.
- The documented API reflects the current public surface and intentionally does not imply that all registered datasets are equally implemented.
