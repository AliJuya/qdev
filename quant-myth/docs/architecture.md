# Architecture

## Purpose

`qmyth` is the deterministic compute layer that sits on top of `qabyss`.

It does not own storage, downloading, or execution. It owns:

- normalized in-memory frame contracts
- reusable research features
- forward-looking labels
- composite recipe frames
- leakage and warmup discipline

## Layered View

- `adapters/`: external read adapters, currently `qabyss`
- `core/`: contracts, checks, feature specs, warmup and leakage rules
- feature families:
  - `indicators/`
  - `path/`
  - `volatility/`
  - `candles/`
  - `flow/`
  - `trend/`
  - `location/`
  - `morphology/`
  - `cross_section/`
  - `state/`
  - `labels/`
- `frames/`: recipe builders that compose primitives into higher-level research tables
- `api.py`: high-level facade over the adapter and coercion boundary

## Primary Boundary

The central abstraction is `FeatureFrame`.

`FeatureFrame` enforces:

- explicit dataset identity
- explicit symbol column
- explicit dataset time column
- normalized symbol values
- normalized timestamps
- stable sorting
- duplicate-key rejection
- metadata propagation through frame attrs

## Stack Position

```text
quant-abyss
  storage + metadata + local read truth
        |
        v
quant-myth
  contracts + features + labels + recipes
        |
        v
research / backtests / modeling pipelines
```

## Current Strengths

- strong contract-first boundary
- broad and modular feature-family separation
- explicit leakage and warmup concepts in the core layer
- package docs already explain user-facing usage well

## Current Repository Gaps Closed In This Pass

- Git history
- Graphify setup
- continuation docs
- ignore-file hygiene

## Current Known Issue

Validation is tracked in [HANDOFF.md](../HANDOFF.md) for the current standalone repo state.
