# Reproducibility

## Goal

QuantAbyss should be operated as a local, deterministic data workspace where the same code and the same local dataset snapshot produce the same read and research results.

## Current Reproducibility Anchors

- package metadata and dependency floor in `pyproject.toml`
- automated tests under `tests/`
- versioned exchange-info and universe JSON snapshots
- explicit request models for local reads through `DataRequest`
- canonical monthly parquet layout under `data/`

## What Is Not Source of Truth

Generated artifacts should be reproducible, not hand-maintained:

- raw archives
- extracted CSV files
- parquet materializations
- ranked export directories
- `research/outputs/`
- future `graphify-out/` artifacts

This docs pass does not change any storage policy, but it documents the intended distinction between durable context and generated output.

## Suggested Reproducibility Workflow

1. Create a clean environment.
2. Install the package in editable mode.
3. Confirm the local data snapshot you intend to work from.
4. Run `python -m pytest`.
5. Run the exact CLI or research command with explicit dates, intervals, and universe names.
6. Capture the resulting commit hash, command line, and any generated output path in a small note or handoff update.

## Research Runs

The current day pipeline writes outputs under `research/outputs/days/<date>/`. Those files are generated artifacts and should not be treated as durable design documentation.

When preserving an important result, prefer:

- a concise Markdown summary in `docs/`
- a reproducible command invocation
- the relevant date range, universe, and interval

## Determinism Gaps

Current known gaps:

- there is no dedicated determinism test suite yet
- Graphify output is not yet part of the validated workflow because Graphify was unavailable in this session
- large ongoing implementation changes in the working tree should be committed atomically before relying on git history as a reproducibility aid
