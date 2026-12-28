# Architecture

## Purpose

QuantAbyss is a local data platform for Binance USD-M futures. It is designed to ingest exchange archives, materialize canonical local datasets, expose those datasets through a stable read API, and feed downstream research workflows.

## Layered View

- `sources/`: exchange-specific discovery and URL logic
- `ingest/`: download, extraction, parquet writing, aggregation, and backfill orchestration
- `catalog/`: exchange-info, universe, manifest, and symbol metadata state
- `datasets/` + `core/` + `engines/`: dataset specifications, request/result models, and Arrow scan dispatch
- `provider/`: end-user API for reads, coverage inspection, gainers, and ranked exports
- `research/phase2/`: research pipeline consuming the provider surface

## Data Lifecycle

1. Source discovery resolves available archives and endpoint paths for Binance USD-M futures.
2. Ingest downloads raw archives into the local storage tree under `data/`.
3. Materialization parses extracted CSV rows and writes canonical monthly parquet partitions.
4. Catalog metadata reflects exchange-info, universes, manifests, and symbol-level state.
5. Dataset scanners read local parquet back through Arrow-backed request handlers.
6. `AbyssAPI` exposes read, coverage, location, gainer, and export operations.
7. Research workflows load API data and write derived artifacts under `research/outputs/`.

## Primary Public Surfaces

### CLI

`python -m qabyss` is the main CLI surface. It currently provides:

- `download-monthly`
- `backfill-monthly`
- `aggregate-klines`
- `export-ranked-klines`

### Python API

`qabyss.provider.abyss_api.AbyssAPI` is the main user-facing Python entrypoint for:

- local dataset reads
- symbol and universe inspection
- coverage inspection
- ranked export generation
- raw/parquet location helpers

See [api.md](api.md) for the documented surface.

### Research Pipeline

`research/phase2/pipeline.py` orchestrates the current day-level research flow:

1. load a multi-day bar window
2. compute features
3. detect and enrich events
4. run signal analysis
5. persist research artifacts

## Current Boundaries

- dataset-specific read semantics live in `qabyss/datasets/`
- engine dispatch is isolated in `qabyss/engines/arrow.py`
- request/result domain models live in `qabyss/core/`
- provider methods should compose lower-level layers rather than implement storage primitives directly
- research code consumes the provider surface instead of reaching directly into storage-path logic

## Known Architectural Debt

These are documented but intentionally unchanged in this pass:

- `qabyss/__main__.py` is larger than a thin CLI entrypoint
- `qabyss/ingest/updater.py` concentrates monthly and daily backfill orchestration
- package-local API docs already exist under `qabyss/provider/ABYSS_API.md`, but repo-level API docs were missing

## Market Scope

The current storage and path conventions are centered on:

- exchange: `binance`
- market: `usdm_futures`

The design has room for additional markets, but this repo currently documents only the present supported runtime surface.
