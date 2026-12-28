# Visual Contracts

`QuantVisus` only accepts normalized contracts above adapters.

## Static Contracts

- `MarketFrame`
- `TradeRecord`
- `SignalRecord`
- `RunManifest`
- `BacktestSummary`
- `PanelSpec`
- `OverlaySpec`
- `DashboardSpec`

## Live Contracts

- `BrokerProfileSnapshot`
- `BrokerHealthSnapshot`
- `PortfolioSnapshot`
- `PositionSnapshot`
- `OrderSnapshot`
- `FillSnapshot`
- `VisualEvent`
- `VisualState`

## Safety Rules

1. No source data mutation.
2. No broker-native payload leakage above adapters.
3. No secrets in metadata.
4. Dashboard builders do not mutate reducer state.


