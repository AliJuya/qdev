import inspect

from qbridge.core.versioning import SchemaTaggedModel
from qbridge.contracts import accounts, balances, capabilities, events, execution_plan, fills, instruments, intents, orders, positions, protection, reconciliation, workflow


BROKER_PREFIXES = ("binance_", "bybit_", "okx_", "lighter_", "ibkr_")
CONTRACT_MODULES = (
    accounts,
    balances,
    capabilities,
    events,
    execution_plan,
    fills,
    instruments,
    intents,
    orders,
    positions,
    protection,
    reconciliation,
    workflow,
)


def test_contract_fields_do_not_leak_broker_specific_names() -> None:
    for module in CONTRACT_MODULES:
        for _, obj in inspect.getmembers(module, inspect.isclass):
            if obj is SchemaTaggedModel or not issubclass(obj, SchemaTaggedModel):
                continue
            for field_name in obj.model_fields:
                assert not field_name.startswith(BROKER_PREFIXES)
