# quant-myth

`quant-myth` is the deterministic compute layer in `qdev/`.

It owns:

- normalized in-memory frame contracts
- feature families
- forward-looking labels
- composite recipe frames
- leakage and warmup discipline
- read adapters that pull normalized data from `qabyss`

It does not own:

- storage
- downloading
- parquet materialization
- broker/execution logic
- research run orchestration

This repo is a parity-first migration from the old `QuantMyth` repo into a clean standalone `src/` layout. The current rule is to preserve the full working compute surface first, then refactor deeper only after parity is stable.

## Public Surface

The import surface remains:

```python
from qmyth import QuantMythAPI, AbyssFrameSource, FeatureFrame, FeatureSpec
```

The main high-level facade is still `QuantMythAPI`.

## Repository Shape

```text
quant-myth/
  src/qmyth/           # runtime package
  tests/               # repo tests
  docs/                # durable docs
  QMYTH_API.md         # detailed package API reference
```

## Install

```powershell
cd C:\vscodedev\qdev\quant-myth
py -3.14 -m pip install -e .[dev]
```

If you want the `QuantMythAPI.from_abyss(...)` convenience path without manually passing an imported `qabyss` package, install the sibling `quant-abyss` repo in the same environment:

```powershell
cd C:\vscodedev\qdev\quant-abyss
py -3.14 -m pip install -e .[dev]
cd C:\vscodedev\qdev\quant-myth
py -3.14 -m pip install -e .[dev]
```

## Validation

```powershell
cd C:\vscodedev\qdev\quant-myth
py -3.14 -m pytest -q
```

## Main Role In The Stack

```text
quant-abyss
  storage + metadata + local read truth
        |
        v
quant-myth
  contracts + features + labels + recipes
        |
        v
quant-research / quant-os / custom studies
```

## Documentation

See:

- [PROJECT_MAP.md](PROJECT_MAP.md)
- [HANDOFF.md](HANDOFF.md)
- [QMYTH_API.md](QMYTH_API.md)
- [docs/architecture.md](docs/architecture.md)
- [docs/data_contract.md](docs/data_contract.md)
- [docs/operations.md](docs/operations.md)
- [docs/reproducibility.md](docs/reproducibility.md)
- [docs/open_questions.md](docs/open_questions.md)
