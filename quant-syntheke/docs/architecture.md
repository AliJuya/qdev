# Architecture

## Purpose

`quant-syntheke` is the explicit shared language of the `qdev/` quant platform.

It exists so the sibling repos do not communicate through:

- ad hoc dictionaries
- raw DataFrame assumptions
- undocumented JSON blobs
- hidden file-layout expectations

Instead, they communicate through typed stable contracts.

## Layer Position

```text
quant-abyss     quant-myth     quant-bridge     quant-visus
      \             |               |               /
       \            |               |              /
        \----------- qsyntheke contracts ----------/
                         |
                         v
                 quant-os / quant-research
```

The producer repos and the consumer repos both depend on the same contract language.

## Package Structure

The package is organized by domain family, not by technical pattern.

- `core/`
  shared base model, enums, invariants
- `time/`
  typed time primitives
- `instruments/`
  exchange, market, symbol identities
- `market/`
  normalized market records
- `data/`
  read request/result shapes
- `features/` and `labels/`
  typed research frame metadata
- `execution/`
  order, fill, lifecycle contracts
- `account/`
  balance, position, portfolio state
- `risk/`
  limits and decisions
- `research/`
  run/artifact manifests
- `events/`
  event envelopes
- `protocols/`
  interface contracts
- `visualization/`
  render-agnostic visual contracts

## Public Boundary

The public boundary is:

- `qsyntheke`
- `qsyntheke.api`

Internal family modules are stable enough to import directly when a repo needs a specific type, but downstream repos should prefer the curated top-level surface unless they have a good reason not to.

## Non-Goals

This repo does not do:

- data ingestion
- feature computation
- strategy logic
- runtime orchestration
- file writing
- chart rendering

Those belong to the sibling repos.
