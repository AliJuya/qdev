# Reproducibility

## Goal

`quant-bridge` should remain reproducible at the contract and facade level even when adapters evolve underneath it.

## Current Reproducibility Anchors

- versioned Pydantic contracts under `src/qbridge/contracts/`
- explicit core invariants under `src/qbridge/core/`
- contract and conformance tests under `tests/`
- architecture docs and ADRs under `docs/`
- Graphify-generated repo context under `graphify-out/`

## Validation Signal

Migration validation command:

- `py -3.14 -m pytest -q`

Current migration signal:

- `30 passed`

## Local vs Durable State

Durable repository context:

- source code under `src/qbridge/`
- docs under `docs/`
- configs under `configs/`
- scripts under `scripts/`
- tests, excluding generated live reports
- `graphify-out/GRAPH_REPORT.md`
- `graphify-out/graph.json`

Local/generated state:

- `tests/live_binance_usdm_report.json`
- `.pytest_cache/`
- `__pycache__/`

## Recommended Workflow

1. run `py -3.14 -m pytest -q`
2. inspect `git status`
3. refresh Graphify with `graphify update .` after meaningful changes
4. record architectural decisions in docs or ADRs rather than relying on chat history

