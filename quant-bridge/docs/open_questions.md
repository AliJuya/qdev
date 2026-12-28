# Open Questions

## Facade Neutrality

- Should `QuantBridge` continue exposing Binance-specific construction helpers on the top-level facade?
- Or should venue-specific bootstrap live behind separate factory layers while the root facade remains strictly generic?

## Live Harness Outputs

- Should `tests/live_binance_usdm_report.json` remain in the `tests/` path as a local ignored artifact?
- Or should live-run outputs move under a dedicated ignored artifact directory?

## Multi-Venue Growth

- What is the next concrete venue after Binance USD-M?
- Are the current adapter and capability contracts already sufficient for that venue, or do they need another abstraction pass first?

## Sync Facade

- Is the synchronous facade intended as a long-term supported surface or only as a convenience layer for scripts and manual operations?

## Reconciliation Depth

- Is the current reconciliation model intended to remain summary-oriented, or will it become a fuller mismatch-classification system with durable recovery state?

