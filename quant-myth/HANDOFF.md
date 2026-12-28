# Handoff

## Date

`2026-06-14`

## Scope

This pass creates `qdev/quant-myth` as the clean standalone successor to the old `QuantMyth` repo.

Completed in this migration pass:

- copied the full `qmyth/` source package into `src/qmyth/`
- copied docs, tests, `QMYTH_API.md`, and `CHANGELOG.md`
- rebuilt the repo shell for a proper `src/` layout
- updated the `qabyss` adapter fallback so it understands both old `QuantAbyss` and new `quant-abyss` sibling repo shapes

## Migration Rule

Parity first:

- do not drop feature families
- do not shrink the compute surface
- do not rewrite formulas casually
- only change what is necessary to make the new standalone repo valid and usable

## Validation Status

Completed in this session from the new repo root:

```powershell
cd C:\vscodedev\qdev\quant-myth
py -3.14 -m pytest -q
```

Observed:

- `20 passed`
- the inherited false EMA/SMA expectation in `tests/unit/test_indicators.py::test_ema_and_sma` was replaced with deterministic numeric expectations on the fixture values

Additional checks completed:

```powershell
py -3.14 -m pip install -e . --no-deps
py -3.14 -c "import qmyth; from qmyth import QuantMythAPI; print(qmyth.__version__)"
py -3.14 -c "from qmyth import QuantMythAPI; api=QuantMythAPI.from_abyss(qabyss_repo='C:/vscodedev/qdev/quant-abyss'); print(type(api).__name__)"
```

Observed:

- editable install works
- `qmyth` imports correctly after install
- `QuantMythAPI.from_abyss(...)` constructs successfully against the new sibling `quant-abyss` repo

## Graphify

Graph refreshed in this pass with:

```powershell
graphify update .
```

Generated artifacts:

- `graphify-out/GRAPH_REPORT.md`
- `graphify-out/graph.json`

## Recommended Next Steps

1. If needed, add a dedicated integration test that exercises a real `qabyss` read path instead of only construction.
2. Decide whether any indicator modules need broader numerical regression coverage beyond the fixed EMA/SMA case.
3. Only then decide whether any compute modules need cleanup beyond parity.
