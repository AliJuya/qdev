# Config Profiles

This document explains how `QuantBridge` profiles work and how they wire a concrete adapter into the public bridge API.

## Why Profiles Exist

A profile is the control-plane description of a bridge connection.

It tells `QuantBridge`:

- which adapter to build
- which venue name to expose
- which broker family it belongs to
- which account id the bridge should operate under
- where credentials live
- which adapter-specific options should be passed through

Profiles keep runtime code clean:

```python
bridge = QuantBridge.from_profile("binance_usdm_main")
```

instead of rebuilding adapter credentials and connection settings inline in every script.

## Profile Location

Profiles are loaded from:

```text
configs/profiles/
```

`QuantBridge.from_profile("binance_usdm_main")` resolves to:

```text
configs/profiles/binance_usdm_main.yaml
```

## Current Profile Schema

The current model is `BrokerProfile` in [src/qbridge/config/profiles.py](../src/qbridge/config/profiles.py:1).

Fields:

- `profile_name`: optional in YAML, auto-filled from the filename
- `adapter`: adapter key such as `binance_usdm`
- `venue`: normalized venue name exposed by the bridge
- `broker`: broker family label such as `binance`
- `account_id`: normalized bridge account id
- `credentials_ref`: path or reference to credential material
- `options`: adapter-specific option bag

## Current Binance Example

The live Binance profile in this repo is:

[configs/profiles/binance_usdm_main.yaml](../configs/profiles/binance_usdm_main.yaml:1)

```yaml
adapter: binance_usdm
venue: binance_usdm
broker: binance
account_id: main
credentials_ref: C:\path\to\binance_secrets.py
options:
  base_url: https://fapi.binance.com
```

## How Profile Loading Works

Profile loading lives in [src/qbridge/config/loader.py](../src/qbridge/config/loader.py:1).

Current behavior:

1. resolve `configs/profiles/<profile_name>.yaml`
2. load YAML
3. inject `profile_name` from the filename if it is missing
4. validate into `BrokerProfile`

## How `QuantBridge.from_profile()` Uses It

Current implementation lives in [src/qbridge/api.py](../src/qbridge/api.py:1).

For the Binance slice:

- `adapter` must be `binance` or `binance_usdm`
- `credentials_ref` or `options.secrets_file` must be present
- `options.base_url` defaults to `https://fapi.binance.com`

Then the bridge constructs a `BinanceUsdmAdapter` and wraps it with `QuantBridge`.

## `credentials_ref`

For the current Binance path, `credentials_ref` points to a Python secrets file that exports:

- `binance_api_key`
- `binance_secret_key`

That loader path is implemented in:

- [src/qbridge/adapters/binance/client.py](../src/qbridge/adapters/binance/client.py:1)

Keep these files out of Git.

## `options`

`options` is intentionally adapter-specific.

For Binance, the important current option is:

- `base_url`

Example production value:

```yaml
options:
  base_url: https://fapi.binance.com
```

Future adapters may use options such as:

- paper/live environment
- REST base URL
- websocket base URL
- subaccount identifiers
- region flags
- account routing options

## Recommended Profile Naming

Use names that encode:

- broker
- venue type
- account purpose

Examples:

- `binance_usdm_main`
- `binance_usdm_paper`
- `bybit_perp_ops`
- `okx_swap_research`

## Recommended Account IDs

`account_id` should be stable and human-meaningful inside your system.

Examples:

- `main`
- `ops`
- `paper`
- `execution_1`

Do not encode secrets into it.

## Adding A New Broker Profile

Example target:

```yaml
adapter: bybit
venue: bybit_linear
broker: bybit
account_id: main
credentials_ref: C:\path\to\bybit_secrets.py
options:
  base_url: https://api.bybit.com
```

This profile alone is not enough. The adapter must also exist and `QuantBridge.from_profile()` must know how to construct it.

## Future-Proofing Rules

- keep `venue` stable because contracts and logs depend on it
- keep `account_id` stable because reconciliation and history surfaces depend on it
- use `options` only for adapter-specific configuration
- do not leak raw broker credential structures into the public API
- prefer explicit profile files over scattered environment-dependent logic

## Current Gaps

The current profile system is intentionally simple.

Not implemented yet:

- environment variable interpolation
- encrypted secret references
- profile inheritance
- per-profile permission policies
- multi-adapter routing from one profile

Those can be added later without changing the public `QuantBridge` read/write surface.

