# Project Map

## Top Level

- `src/qmyth/`: source package for normalized frame contracts, features, labels, and recipe builders
- `tests/`: unit and integration tests
- `docs/`: repo-level operations, architecture, reproducibility, and open questions
- `QMYTH_API.md`: detailed package API and contract reference

## `src/qmyth/` Ownership

- `api.py`: high-level facade for reading via `qabyss` and coercing into `FeatureFrame`
- `adapters/`: external read adapters, currently `qabyss`
- `core/`: data contracts, feature specs, leakage checks, warmup rules, execution metadata, and types
- `indicators/`: classical technical primitives
- `path/`: path-dependent return and shape metrics
- `volatility/`: realized-volatility and ATR-derived features
- `candles/`: candle geometry and quality metrics
- `flow/`: taker and participation features
- `trend/`: trend-structure and rally heuristics
- `location/`: support, resistance, range, supply, and lateness metrics
- `morphology/`: higher-level bar-path heuristics
- `cross_section/`: cross-sectional ranks and related transforms
- `state/`: online/stateful statistical helpers
- `labels/`: forward-looking labels and targets
- `frames/`: composite feature and recipe builders
- `utils/`: frame, numeric, time, and resampling helpers

## Primary Boundary

The main package boundary is `FeatureFrame`.

It normalizes external DataFrames and `qabyss` reads into one strict in-memory contract before any feature or label logic runs.

## Durable Context

- `README.md`
- `QMYTH_API.md`
- `CHANGELOG.md`
- `PROJECT_MAP.md`
- `HANDOFF.md`
- `docs/`
- `graphify-out/GRAPH_REPORT.md`
- `graphify-out/graph.json`
