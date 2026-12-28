# Reproducibility

## Why it matters here

Although `quant-syntheke` is not a runtime repo, reproducibility still matters because contract drift breaks determinism across the rest of the platform.

If two repos interpret the same object differently, reproducibility is already lost.

## Current Reproducibility Anchors

- frozen typed models
- centralized invariants
- normalized symbols
- normalized UTC timestamps
- explicit enums
- explicit manifest shapes

## Repo-Level Rule

Changes to contracts should be treated like schema migrations, not ordinary refactors.

That means:

- understand downstream impact first
- prefer additive evolution
- update tests when semantics change
- update docs when shape or meaning changes

## Downstream Impact

This repo will eventually be installed in editable mode inside sibling repos.

That means a contract change here can affect:

- research artifacts
- backtest event records
- portfolio snapshots
- broker normalization layers
- visualization adapters

So even though this repo is small, it is high leverage.
