# quant-abyss

`quant-abyss` is the standalone market-data repo in `qdev/`.

Its job is to own:

- exchange and universe catalogs
- archive discovery and download
- parquet materialization
- local Arrow-backed reads
- coverage inspection
- ranked exports
- the legacy Abyss research helpers that still depend on this surface

This repo is a parity-first migration from the old `QuantAbyss` repo into a clean `src/` layout. The rule for this phase is simple: nothing important from old Abyss gets dropped just because the repo shape is cleaner now.

## Public Surface

The import surface stays familiar:

```python
from qabyss import AbyssAPI, DataRequest
from qabyss.api import Abyss
```

`Abyss` is a thin alias over `AbyssAPI`.

The main CLI surface remains:

```powershell
py -3.14 -m qabyss --help
```

After editable install, there is also a console entrypoint if your Python `Scripts` directory is on `PATH`:

```powershell
qabyss --help
```

## Repository Shape

```text
quant-abyss/
  src/qabyss/          # runtime package
  tests/               # repo tests
  scripts/             # operator-facing helper scripts
  research/            # legacy Abyss research helpers and pipelines
  docs/                # durable docs
```

## Install

Core install:

```powershell
cd C:\vscodedev\qdev\quant-abyss
py -3.14 -m pip install -e .[dev]
```

If you want the contract adapter methods that emit `qsyntheke` models, install the sibling contracts repo in the same environment first:

```powershell
cd C:\vscodedev\qdev\quant-syntheke
py -3.14 -m pip install -e .[dev]
cd C:\vscodedev\qdev\quant-abyss
py -3.14 -m pip install -e .[dev]
```

## Validation

```powershell
cd C:\vscodedev\qdev\quant-abyss
py -3.14 -m pytest -q
py -3.14 -m qabyss --help
```

## Scope Notes

- default storage root is still repo-local `data/` unless `QABYSS_DATA_ROOT` overrides it
- current documented market support is still `binance/usdm_futures`
- `research/outputs/` remains generated runtime output and is not part of the repo source of truth

## Documentation

See:

- [PROJECT_MAP.md](PROJECT_MAP.md)
- [HANDOFF.md](HANDOFF.md)
- [docs/architecture.md](docs/architecture.md)
- [docs/data_contract.md](docs/data_contract.md)
- [docs/api.md](docs/api.md)
- [docs/operations.md](docs/operations.md)
- [docs/reproducibility.md](docs/reproducibility.md)
- [docs/open_questions.md](docs/open_questions.md)
