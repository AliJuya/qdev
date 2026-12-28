# quant-syntheke Handoff

## Current Status

This repo was created as the first clean standalone repo inside `qdev/`.

Implemented in this pass:

- clean standalone repo shell
- package import name `qsyntheke`
- migrated contract families from the stronger existing contract body:
  - core
  - time
  - instruments
  - market
  - data
  - features
  - labels
  - execution
  - account
  - risk
  - research
  - events
  - protocols
  - visualization
- public package surface through:
  - `src/qsyntheke/api.py`
  - `src/qsyntheke/__init__.py`
- typed package markers:
  - `_version.py`
  - `py.typed`
- unit tests
- durable docs

## Design Rules

- this repo stays contracts-only
- do not add runtime glue
- do not add research logic
- do not add broker adapters
- do not add visualization renderers
- add new families only when at least one sibling repo truly needs them

## Immediate Next Steps

1. verify downstream import style against `quant-abyss`, `quant-myth`, `quant-bridge`, and `quant-visus`
2. add canonical JSON fixtures only when cross-repo conformance tests need them
3. keep package naming stable while the sibling repos are migrated into `qdev/`
