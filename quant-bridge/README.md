# quant-bridge

`quant-bridge` is the broker and exchange execution connectivity layer in `qdev/`.

It gives the rest of the stack one internal execution language and hides venue-specific transport details behind adapters.

It owns:

- broker-neutral execution contracts
- account-state and history contracts
- capability negotiation
- adapter isolation
- normalized order, fill, balance, and position reads
- normalized event surfaces
- execution reconciliation hooks

It does not own:

- alpha
- strategy logic
- portfolio construction
- accounting truth

This repo is a parity-first migration from the old `QuantBridge` repo into a clean standalone `src/` layout. The rule for this pass is to preserve the working bridge surface first, then refactor deeper only after parity is stable.

## Public Surface

The import surface remains:

```python
from qbridge import QuantBridge, OrderIntent, CancelIntent
from qbridge.sync import SyncQuantBridge
```

The main high-level facade is still `QuantBridge`.

## Repository Shape

```text
quant-bridge/
  src/qbridge/         # runtime package
  tests/               # contract, behavior, and live harness tests
  docs/                # durable docs
  configs/             # bridge profile configuration
  scripts/             # manual repo-level utilities
```

## Install

```powershell
cd C:\vscodedev\qdev\quant-bridge
py -3.14 -m pip install -e .[dev]
```

## Quickstart

From the repo root:

```powershell
py -3.14 -m pytest -q
py -3.14 scripts\live_binance_smoke.py commands
py -3.14 scripts\live_binance_smoke.py summary
```

Create a bridge from a profile:

```python
from qbridge.api import QuantBridge

bridge = QuantBridge.from_profile("binance_usdm_main")
```

Or directly from a Binance secrets file:

```python
from qbridge.api import QuantBridge

bridge = QuantBridge.from_binance_secrets_file(
    account_id="main",
    path=r"C:\path\to\binance_secrets.py",
)
```

## Main Role In The Stack

```text
quant-os / quant-research
        |
        v
quant-bridge
  broker connectivity + normalized execution/account surfaces
```

## Live Tools

Read-only live explorer:

```powershell
py -3.14 scripts\live_binance_smoke.py commands
py -3.14 scripts\live_binance_smoke.py account-state
py -3.14 scripts\live_binance_smoke.py order-history --symbol ETHUSDT --limit 20
```

Live trading harness:

```powershell
py -3.14 tests\live_binance_usdm.py
```

The explorer is intentionally read-only. The harness is for explicit live order-lifecycle testing.

## Documentation

See:

- [PROJECT_MAP.md](PROJECT_MAP.md)
- [HANDOFF.md](HANDOFF.md)
- [docs/getting_started.md](docs/getting_started.md)
- [docs/api_reference.md](docs/api_reference.md)
- [docs/binance_trading.md](docs/binance_trading.md)
- [docs/config_profiles.md](docs/config_profiles.md)
- [docs/adapter_authoring.md](docs/adapter_authoring.md)
- [docs/architecture.md](docs/architecture.md)
- [docs/operations.md](docs/operations.md)
- [docs/reproducibility.md](docs/reproducibility.md)
- [docs/open_questions.md](docs/open_questions.md)
