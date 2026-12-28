# Operations

## Environment Setup

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
py -3.14 -m pip install --upgrade pip
py -3.14 -m pip install -e .[dev]
```

## Basic Validation

```powershell
py -3.14 -m pytest -q
py -3.14 -m qabyss --help
```

## CLI Commands

### Download One Month

```powershell
py -3.14 -m qabyss download-monthly --symbol BTCUSDT --dataset klines --interval 1m --month 2026-04
```

### Backfill Monthly Data

```powershell
py -3.14 -m qabyss backfill-monthly --universe historical_download --dataset klines --interval 1m --start 2026-01 --end 2026-04
```

Modes:

- `full`
- `download`
- `materialize`

### Aggregate Klines

```powershell
py -3.14 -m qabyss aggregate-klines --symbol BTCUSDT --source-interval 1m --target-interval 5m
```

### Export Ranked Klines

```powershell
py -3.14 -m qabyss export-ranked-klines --universe historical_download --date 2026-04-16 --interval 1m --output-dir exports\ranked
```

## Operational Scripts

Available helper scripts include:

- `scripts/build_exchange_info.py`
- `scripts/build_universe.py`
- `scripts/download_symbol.py`
- `scripts/backfill_monthly.py`
- `scripts/backfill_daily.py`
- `scripts/aggregate_klines.py`
- `scripts/export_ranked_klines.py`
- `scripts/inspect_symbol.py`
- `scripts/repair_symbol.py`
- `scripts/update_monthly.py`

Research entrypoints live under `research/scripts/`.

## Repository Hygiene

Use:

```powershell
git status --short --untracked-files=all
```

Current ignore policy added in this pass:

- `research/outputs/` is ignored by Git
- local assistant/editor state such as `.claude/` is ignored
- Graphify scans exclude storage, generated outputs, caches, and `graphify-out/`

## Graphify Runbook

Expected generated artifacts:

- `graphify-out/GRAPH_REPORT.md`
- `graphify-out/graph.json`
- optionally `graphify-out/graph.html`

Expected repo configuration:

- root `.graphifyignore`

Preferred update command when Graphify is installed:

```powershell
graphify . --update
```

Some environments may expose Graphify through a wrapper command instead of a direct executable. In either case, run the update from the repo root and verify that the expected files appear under `graphify-out/`.

Status in this repo:

- Graphify should be run after meaningful source changes
- `graphify-out/` is generated context and stays out of Git

## Active-Use Constraint

This repo is the clean standalone successor to the old Abyss repo. The current priority is parity and correctness first, then deeper refactor.
