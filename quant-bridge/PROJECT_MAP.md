# Project Map

## Top Level

- `src/qbridge/`: source package for broker-neutral execution contracts, adapters, events, and runtime facade
- `configs/`: profile definitions for concrete bridge setups
- `docs/`: durable human and AI continuation context, architecture docs, ADRs, and API references
- `tests/`: contract, conformance, and adapter-facing validation
- `scripts/`: manual repo-level utilities such as the read-only live smoke wrapper

## `src/qbridge/` Ownership

- `api.py`: main async public facade
- `sync/`: synchronous wrapper over the async bridge facade
- `core/`: shared primitives such as ids, invariants, decimal, errors, enums, time, and versioning
- `contracts/`: versioned broker-neutral domain contracts
- `adapters/`: broker/exchange integration boundary
- `events/`: event bus, codec, replay, and journal primitives
- `stores/`: event-log and snapshot store abstractions
- `instruments/`: instrument normalization, precision, filters, and symbol resolution
- `registry/`: registry modules for adapters, capabilities, workflows, accounts, and instruments
- `config/`: profile loading, defaults, and schema
- `security/`: credentials, permissions, redaction, and secrets helpers

## Adapter Surface

- `adapters/protocol.py`: runtime adapter contract
- `adapters/base.py`: abstract base adapter
- `adapters/binance/`: Binance USD-M concrete implementation
- `adapters/simulator/`: simulator-oriented starter slice

## Tests

- `tests/test_*.py`: core contract and behavior coverage
- `tests/conformance/`: explicit adapter and event contract checks
- `tests/live_binance_usdm.py`: live harness
- `tests/live_binance_usdm_report.json`: generated local live-run artifact and intentionally ignored by Git

## Durable Context

- `README.md`
- `CHANGELOG.md`
- `PROJECT_MAP.md`
- `HANDOFF.md`
- `docs/`
- `configs/`
- `scripts/`
