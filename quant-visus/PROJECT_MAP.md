# Project Map

## Purpose

`quant-visus` is the visualization and monitoring layer for `qdev/`. It consumes normalized contracts and emits dashboards, reports, and live visual state.

## Top Level

- `src/qvisus/`
  runtime package
- `apps/`
  thin entrypoints for report rendering, dashboard serving, and live bootstrapping
- `configs/`
  YAML dashboard, panel, and theme definitions
- `docs/`
  durable architecture and authoring docs
- `tests/`
  contract, reducer, adapter, and renderer tests

## Package Ownership

- `src/qvisus/core/`
  invariants, ids, versioning, dashboard specs, registry, and theme/layout primitives
- `src/qvisus/contracts/`
  normalized visual contracts for market data, runs, trades, panels, overlays, and broker state
- `src/qvisus/charts/`
  reusable dynamic market-chart builder plus matplotlib chart renderer API
- `src/qvisus/adapters/`
  boundary mappers from upstream repos into visual contracts
- `src/qvisus/sources/`
  source abstractions for static artifacts, files, replay, and live feeds
- `src/qvisus/state/`
  pure reducer/store logic for live visual state
- `src/qvisus/components/`
  reusable component-spec builders
- `src/qvisus/dashboards/`
  higher-level dashboard builders
- `src/qvisus/renderers/`
  renderer backends that consume dashboard specs
- `src/qvisus/reports/`
  export surfaces
- `src/qvisus/plugins/`
  extension contracts and registry
- `src/qvisus/security/`
  redaction and safe-display rules
- `src/qvisus/observability/`
  logging and alert hooks

## Current State

- Static backtest/report rendering is implemented.
- A reusable builder-style market chart API is implemented for static PNG output.
- `QuantBridge` integration is normalized at the contract layer and live-state layer.
- The live server/runtime is scaffolded and explicitly incomplete.
