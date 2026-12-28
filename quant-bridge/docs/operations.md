# Operations

## Validation

Run the automated suite:

```powershell
py -3.14 -m pytest -q
```

## Graphify

Refresh the repository graph with:

```powershell
graphify update .
```

Primary generated artifacts:

- `graphify-out/GRAPH_REPORT.md`
- `graphify-out/graph.json`

## Git Workflow

Inspect repository state:

```powershell
git status --short --untracked-files=all
```

Refresh the graph after meaningful source or documentation changes:

```powershell
graphify update .
```

## Live Harness

The live Binance harness is located at `tests/live_binance_usdm.py`.

The generated report path defaults to:

```text
tests/live_binance_usdm_report.json
```

That report is ignored by Git and treated as a local operational artifact.

## Configuration

Current profiles:

- `configs/profiles/binance_usdm_main.yaml`
- `configs/profiles/simulator_demo.yaml`

Profile-backed construction is documented in [docs/api_reference.md](api_reference.md).

