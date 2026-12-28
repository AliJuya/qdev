# quant-syntheke Project Map

## Purpose

`quant-syntheke` is the shared contract repo for the `qdev/` sibling workspace.

It exists to define durable typed boundaries between the quant repos without pulling runtime or business logic into one shared mess.

## Top-Level Layout

- `src/qsyntheke/`
  package source
- `tests/unit/`
  contract instantiation and import-surface tests
- `docs/`
  durable architecture and operations docs
- `.vscode/settings.json`
  local editor hints for `src/`

## Package Layout

- `api.py`
  curated public export surface
- `__init__.py`
  package export surface
- `_version.py`
  package version constant
- `py.typed`
  typing marker for downstream repos
- family directories:
  - `core/`
  - `time/`
  - `instruments/`
  - `market/`
  - `data/`
  - `features/`
  - `labels/`
  - `execution/`
  - `account/`
  - `risk/`
  - `research/`
  - `events/`
  - `protocols/`
  - `visualization/`

## Ownership Rule

This repo owns:

- schemas
- enums
- invariants
- protocol definitions
- stable manifest shapes

This repo does not own:

- downloading
- storage
- feature computation
- strategy execution
- backtests
- research studies
- charts

## Downstream Consumers

- `quant-abyss`
  market/data contracts
- `quant-myth`
  feature/label/data contracts
- `quant-bridge`
  execution/account/risk contracts
- `quant-os`
  strategy/risk/execution/portfolio/runtime contracts
- `quant-research`
  dataset/feature/label/research manifest contracts
- `quant-visus`
  visualization and artifact contracts
