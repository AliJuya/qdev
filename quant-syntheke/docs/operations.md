# Operations

## Local Setup

```powershell
cd C:\vscodedev\qdev\quant-syntheke
py -3.14 -m pip install -e .[dev]
```

## Test

```powershell
cd C:\vscodedev\qdev\quant-syntheke
py -3.14 -m pytest -q
```

## Editor

VSCode local settings already point analysis at `src/`.

If a sibling repo installs this repo in editable mode, the types and contracts should appear normally in IntelliSense.

## Dependency Discipline

This repo should stay minimal.

Allowed runtime dependency:

- `pydantic`

Anything else requires a strong reason.

Do not pull in:

- pandas
- numpy
- plotting libraries
- broker SDKs
- exchange clients

## Artifact Hygiene

This repo should not produce heavy generated outputs as part of normal use.

The default ignored categories are:

- test caches
- build artifacts
- graph output
- local venvs
