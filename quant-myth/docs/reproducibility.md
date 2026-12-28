# Reproducibility

## Goal

`qmyth` should remain reproducible as a deterministic compute layer over a stable upstream data source.

## Current Reproducibility Anchors

- explicit `FeatureFrame` boundary
- dataset-specific frame contracts
- feature-spec, warmup, and leakage primitives
- package tests
- repository graph context under `graphify-out/`
- package docs under `README.md` and `QMYTH_API.md`

## Local vs Durable State

Durable repository context:

- source code under `src/qmyth/`
- tests under `tests/`
- package docs
- repo docs
- `graphify-out/GRAPH_REPORT.md`
- `graphify-out/graph.json`

Generated/local state:

- `__pycache__/`
- `.pytest_cache/`

## Validation Caveat

The current validation state should always be read from [HANDOFF.md](../HANDOFF.md), because migration and parity work can change it.

## Recommended Workflow

1. run `py -3.14 -m pytest -q`
2. inspect `git status`
3. refresh Graphify with `graphify update .` after meaningful changes
4. record known correctness gaps in `HANDOFF.md` until they are resolved
