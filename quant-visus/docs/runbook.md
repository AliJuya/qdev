# Runbook

## Install

```powershell
py -3.14 -m pip install -e .[dev]
```

## Validate

```powershell
py -3.14 -m pytest -q
```

## Render A Backtest Dashboard

```powershell
python -m apps.qvisus_report.main backtest C:\path\to\run --output backtest.html
```

## Render A Trade View

```powershell
python -m apps.qvisus_report.main trade C:\path\to\run T-001 C:\path\to\candles.csv --output trade.html
```

## Run The Live Positions Dashboard

```powershell
python -m apps.qvisus_live.main binance_usdm_main
```

The command starts a local HTTP server, opens the page automatically, and streams updates from `QuantBridge`.

## Generate Graphify Context

```powershell
graphify update .
```

