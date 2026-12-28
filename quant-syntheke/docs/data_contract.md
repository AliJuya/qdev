# Data Contract

## Contract Philosophy

Every contract in `qsyntheke` must be:

- typed
- normalized
- serializable
- explicit about meaning
- safe to exchange across repos

If a value is critical to interpretation, it must be a field, not an implicit convention.

## Normalization Rules

Current normalization behavior includes:

- symbol values are normalized to uppercase
- timestamps are normalized to UTC-aware datetimes
- invariant aliases use explicit named types like `NonEmptyText`

These rules live in the contract package so downstream repos do not each invent their own slightly different version.

## Current Durable Families

### Market

- `Bar`
- `Kline`
- `Trade`
- `AggTrade`
- `SymbolMetadataSnapshot`
- `UniverseMembership`

### Execution

- `OrderIntent`
- `OrderState`
- `SubmissionReceipt`
- `Fill`
- `BrokerCapabilities`

### Portfolio

- `BalanceSnapshot`
- `PositionSnapshot`
- `PortfolioSnapshot`
- `PortfolioTarget`

### Risk

- `RiskLimitSnapshot`
- `RiskDecision`

### Research

- `ArtifactRef`
- `RunManifest`

### Events

- `EventType`
- `EventEnvelope`

## Protocol Boundary

The protocol family captures interface contracts for sibling repos:

- `DataSource`
- `Broker`
- `Strategy`
- `RiskModel`
- `ArtifactStore`
- `Visualizer`

These are intentionally lightweight. They define shape and expectation, not implementation.

## Versioning Principle

Contract changes must be conservative.

Preferred changes:

- additive optional fields
- new families
- new enum members only when downstream semantics are clear

Avoid:

- breaking field renames
- changing meaning of existing fields
- mixing transport/runtime concerns into the contracts
