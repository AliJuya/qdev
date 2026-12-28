# Handoff

## Session Scope

Date: `2026-06-14`

This session created `qdev/quant-abyss` as the clean standalone successor to the old `QuantAbyss` repo.

The migration rule for this pass was parity first:

- copy durable source, docs, tests, scripts, and research helpers
- exclude local data, caches, zips, Graphify output, and generated research artifacts
- fix repo-shape breakage introduced by moving to `src/`
- keep the public `qabyss` surface intact while adding a cleaner package shell

## Completed

- created the standalone repo shell under `qdev/quant-abyss`
- copied the old `qabyss/` package into `src/qabyss/`
- copied root docs, tests, scripts, and `research/phase2` / `research/scripts`
- excluded `data/`, `research/outputs/`, `graphify-out/`, `__pycache__/`, and archive junk from the new repo
- added a real `pyproject.toml` for the `src/` layout
- added `.vscode/settings.json`
- added `qabyss/api.py`, `qabyss/_version.py`, and `qabyss/py.typed`
- fixed default data-root resolution so `src/` layout still resolves repo-root `data/`
- retargeted the optional contract adapter from the old `quantsyntheke` name to the new `qsyntheke` repo/package

## Important Migration Notes

### Public import stability

The package name remains `qabyss`.

That means old-style imports still work:

```python
from qabyss import AbyssAPI, DataRequest
```

### Editable-install expectation

Because the repo now uses a proper `src/` layout, local development should use editable install instead of relying on repo-root import leakage:

```powershell
py -3.14 -m pip install -e .[dev]
```

### Optional contract adapter

`qabyss.provider.syntheke` remains optional. It only matters when consumers explicitly request contract-shaped outputs. It now targets the sibling `qsyntheke` package.

## Validation Status

Completed in this session:

```powershell
cd C:\vscodedev\qdev\quant-abyss
py -3.14 -m pytest -q
py -3.14 -m qabyss --help
```

Observed:

- pytest passed cleanly in the new standalone repo shape
- `py -3.14 -m qabyss --help` works after editable install
- the generated `qabyss.exe` script is not on the current shell `PATH`, so `qabyss --help` is not portable unless the Python Scripts directory is added to `PATH`

Graphify has also been generated for this repo:

- `graphify-out/GRAPH_REPORT.md`
- `graphify-out/graph.json`

## Recommended Next Steps

1. Verify CLI parity for the main commands beyond `--help`.
2. Decide which `research/phase2` pieces stay here short-term and which belong in future `quant-research`.
3. Audit whether any old operational docs or helper scripts still reference the pre-migration repo path assumptions.
4. Start the next sibling repo migration only after Abyss parity feels stable in practice.
