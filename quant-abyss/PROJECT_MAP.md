# Project Map

## Top Level

- `src/qabyss/`: primary Python package and the runtime source of truth
- `scripts/`: operator-facing helpers for metadata refresh, download, backfill, repair, and export workflows
- `research/`: legacy Abyss research modules and runnable research scripts preserved for parity
- `tests/`: automated validation for provider, ingest, parser, path, universe, and export behavior
- `docs/`: durable repo documentation and continuation context

## `src/qabyss/` Ownership

- `catalog/`: exchange-info, universe, manifest, and symbol metadata loading/writing
- `config/`: storage settings and dataset compatibility shims
- `core/`: request/result domain models for local data reads
- `datasets/`: dataset specs and Arrow-backed scan implementations
- `engines/`: read/scan dispatch over dataset scanners
- `ingest/`: raw download, extraction, parquet writing, aggregation, and backfill orchestration
- `provider/`: user-facing API, coverage, gainers, exports, and optional contract adapters
- `schemas/`: row-level schemas used by parsers and materialization
- `sources/`: exchange-specific source adapters, currently Binance-focused
- `utils/`: paths, time helpers, hashing, and logging utilities
- `validation/`: checksum, gap, row-count, and validation helpers

## Operational Entry Points

- `py -3.14 -m qabyss`: package CLI
- `scripts/build_exchange_info.py`: refresh tracked exchange-info snapshots
- `scripts/build_universe.py`: refresh tracked universe snapshots
- `scripts/backfill_monthly.py`: monthly backfill helper
- `scripts/backfill_daily.py`: daily backfill helper
- `scripts/aggregate_klines.py`: materialize higher intervals from stored lower-interval klines
- `scripts/export_ranked_klines.py`: ranked snapshot/day export helper

## Research Surface

- `research/phase2/loader.py`: day-level loading window construction
- `research/phase2/features.py`: feature computation
- `research/phase2/events.py`: event detection and enrichment
- `research/phase2/signals.py`: signal analysis and aggregation
- `research/phase2/pipeline.py`: end-to-end day pipeline orchestration
- `research/scripts/*.py`: runnable research workflows and smoke helpers

## Generated and Local-Only Areas

- `data/`: local market-data storage root; ignored by Git and excluded from Graphify
- `exports/`: generated export outputs
- `research/outputs/`: generated research artifacts
- `graphify-out/`: generated repo graph artifacts
- `.pytest_cache/`, `__pycache__/`, `.venv/`: local machine state

## Known Architectural Concentration

- `src/qabyss/__main__.py` is still a large CLI dispatch surface
- `src/qabyss/ingest/updater.py` still concentrates monthly and daily backfill orchestration
- `research/phase2/` is still a legacy co-located research layer and should eventually move into `quant-research`
