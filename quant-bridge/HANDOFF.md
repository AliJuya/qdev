# Handoff

## Date

`2026-06-14`

## Scope

This pass creates `qdev/quant-bridge` as the clean standalone successor to the old `QuantBridge` repo.

Completed in this migration pass:

- copied the full `qbridge/` package into `src/qbridge/`
- copied configs, docs, scripts, tests, `README.md`, `PROJECT_MAP.md`, `HANDOFF.md`, and `CHANGELOG.md`
- rebuilt the repo shell for a proper `src/` layout
- added standalone packaging metadata, type markers, and VS Code settings
- fixed the profile loader so `QuantBridge.from_profile(...)` can resolve `configs/profiles/` from the repo root even when the current working directory is elsewhere
- fixed the live smoke wrapper so it works with the new `src/` layout

## Migration Rule

Parity first:

- do not drop contracts
- do not shrink the adapter or facade surface
- do not rewrite live behavior casually
- only change what is necessary to make the new standalone repo valid and usable

## Validation Status

Completed in this session from the new repo root:

```powershell
cd C:\vscodedev\qdev\quant-bridge
py -3.14 -m pytest -q
```

Observed:

- `30 passed`

Additional checks completed:

```powershell
py -3.14 -m pip install -e . --no-deps
py -3.14 scripts\live_binance_smoke.py commands
py -3.14 -c "import qbridge; from qbridge.api import QuantBridge; print(qbridge.__version__)"
```

Observed:

- editable install works
- the read-only smoke wrapper works in the new `src/` layout
- `QuantBridge.from_profile("binance_usdm_main")` resolves from outside the repo when the default root is used

## Graphify

Graph refreshed in this pass with:

```powershell
graphify update .
```

Generated artifacts:

- `graphify-out/GRAPH_REPORT.md`
- `graphify-out/graph.json`

## Recommended Next Steps

1. Add mapper-level regression tests for Binance account/order/trade/income payload normalization if gaps remain.
2. Decide whether account-history pagination and cursor semantics should become first-class models instead of simple parameters.
3. Decide whether `get_position_pnl()` should project from `get_account_state()` for adapters that expose richer account snapshots.
4. If the repo becomes the new canonical bridge, decide whether to keep the machine-local default `credentials_ref` in `configs/profiles/binance_usdm_main.yaml` or replace it with a template profile plus local override.
5. Only after parity is stable, consider deeper cleanup of docs, live tooling, and additional adapters.
