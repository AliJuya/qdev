# Operations

## Validation

Run the test suite:

```powershell
py -3.14 -m pytest -q
```

See [HANDOFF.md](../HANDOFF.md) for the current validation state.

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

Refresh Graphify after meaningful source or documentation changes.

## Package Docs

Primary user-facing docs:

- [README.md](../README.md)
- [QMYTH_API.md](../QMYTH_API.md)

Use the repo-level docs here for operational and continuation context rather than duplicating package usage guidance.
