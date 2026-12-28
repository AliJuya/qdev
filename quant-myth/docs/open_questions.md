# Open Questions

## Indicator Correctness

- Is the failing EMA/SMA test exposing a real implementation bug?
- Or is the test expectation too specific for the sample series?

## Formula Governance

- Which feature families are considered stable contracts versus first-pass heuristics?
- Should that distinction be documented more formally by family or by module?

## Registry Growth

- Will the current core registry and feature-spec layer become the canonical discovery mechanism for the package?
- Or is it intended to remain a light helper while direct imports stay primary?

## Agg-Trade Coverage

- Which agg-trade-native features should be promoted next to match the maturity of the kline feature surface?

## Documentation Shape

- Should `QMYTH_API.md` remain the primary package reference, with repo docs focused only on operations and continuation?
- Or should the API reference eventually move under `docs/` for consistency with the other repos?
