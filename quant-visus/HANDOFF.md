# Handoff

## Date

`2026-06-14`

## Scope

This pass creates `qdev/quant-visus` as the clean standalone successor to the old `QuantVisus` repo.

Completed in this migration pass:

- copied the full `qvisus/` package into `src/qvisus/`
- copied apps, configs, docs, tests, and root durable docs
- rebuilt the repo shell for a proper `src/` layout
- added standalone packaging metadata, type markers, and VS Code settings
- fixed the live bridge loader so it understands both new `quant-bridge` and old `QuantBridge` sibling repo shapes

## Migration Rule

Parity first:

- do not shrink the visual surface
- do not drop apps, configs, or tests
- do not rewrite render/runtime behavior casually
- only change what is necessary to make the new standalone repo valid and usable

## Validation Status

Completed in this session from the new repo root:

```powershell
cd C:\vscodedev\qdev\quant-visus
py -3.14 -m pytest -q
```

Observed:

- `18 passed`

Additional checks completed:

```powershell
py -3.14 -m pip install -e . --no-deps
py -3.14 -c "import qvisus; from qvisus.api import render_backtest_run; print(qvisus.__version__)"
py -3.14 -m apps.qvisus_live.main -h
py -3.14 -m apps.qvisus_report.main -h
py -3.14 -m apps.qvisus_dashboard.main -h
py -3.14 -c "from qvisus.live.bridge_loader import build_bridge_from_profile; bridge = build_bridge_from_profile('binance_usdm_main'); print(bridge.account_id)"
```

Observed:

- editable install works
- the `qvisus` import surface works after install
- all three app entrypoints parse correctly from the new repo root
- the live bridge loader resolves the new sibling `quant-bridge` repo and builds a profile-backed `QuantBridge` instance successfully

## Graphify

Graph refreshed in this pass with:

```powershell
graphify update .
```

Generated artifacts:

- `graphify-out/GRAPH_REPORT.md`
- `graphify-out/graph.json`

## Recommended Next Steps

1. Decide whether lightweight console-script wrappers should be added later, or whether repo-root `python -m apps...` remains the intended usage.
2. Deepen the partial `qabyss`, `qmyth`, and `qresearch` adapters only after `quant-os` and `quant-research` are migrated.
3. If live runtime work resumes, decide whether the current polling-based bridge loop stays as the baseline or should be replaced by a real event stream.
