# quant-syntheke

`quant-syntheke` is the frozen shared contract repo for the `qdev/` platform.

Its role is narrow and strict:

- define stable typed schemas
- define stable inter-repo protocol interfaces
- define normalization and invariant rules at package boundaries
- give producer repos and consumer repos one shared language

It is intentionally not:

- a data reader
- a strategy engine
- a broker adapter
- a backtester
- a research runner
- a visualization system

## Repo Role

`quant-syntheke` sits underneath the sibling repos:

- `quant-abyss`
- `quant-myth`
- `quant-bridge`
- `quant-visus`
- `quant-os`
- `quant-research`

Those repos keep their own internal domain models where needed, but when they exchange durable typed objects, manifests, or protocol-level interfaces, this repo is the source of truth.

## Public Surface

The import surface is:

```python
from qsyntheke import Bar, Trade, AggTrade, OrderIntent, Fill, PortfolioSnapshot
```

For more focused imports:

```python
from qsyntheke.market.bar import Bar
from qsyntheke.execution.order_intent import OrderIntent
from qsyntheke.protocols.strategy import Strategy
```

## Current Contract Families

- `core`
  - base model
  - enums
  - invariants
- `time`
  - timestamps
  - timeframes
  - time ranges
- `instruments`
  - exchange
  - market type
  - symbol
- `market`
  - `Bar`
  - `Kline`
  - `Trade`
  - `AggTrade`
  - symbol metadata
- `data`
  - data request/result contracts
- `features`
  - feature specs and frames
- `labels`
  - label specs and frames
- `execution`
  - order intent
  - order state
  - submission receipt
  - fill
  - broker capabilities
- `account`
  - balance
  - position
  - portfolio
- `risk`
  - limits
  - decisions
- `research`
  - artifact references
  - run manifest
- `events`
  - event type
  - event envelope
- `protocols`
  - data source
  - broker
  - strategy
  - risk model
  - artifact store
  - visualizer
- `visualization`
  - series
  - panels
  - components
  - dashboards

## Install

```powershell
cd C:\vscodedev\qdev\quant-syntheke
py -3.14 -m pip install -e .[dev]
```

## Tests

```powershell
cd C:\vscodedev\qdev\quant-syntheke
py -3.14 -m pytest -q
```

## Documentation

See:

- [PROJECT_MAP.md](PROJECT_MAP.md)
- [docs/architecture.md](docs/architecture.md)
- [docs/data_contract.md](docs/data_contract.md)
- [docs/reproducibility.md](docs/reproducibility.md)
- [docs/operations.md](docs/operations.md)
- [docs/open_questions.md](docs/open_questions.md)

## Initial Migration Decision

This repo starts from the stronger contract body we already built, but it is now being re-homed into a clean standalone repo under `qdev/`.

The rule is:

- keep this repo focused on contracts only
- do not let runtime glue, research glue, or compatibility junk leak into it
