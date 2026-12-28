from qbridge.contracts.events import (
    BalanceUpdated,
    BrokerDisconnected,
    BrokerReconnected,
    OrderAccepted,
    OrderCanceled,
    OrderExpired,
    OrderFilled,
    OrderPartiallyFilled,
    OrderRejected,
    OrderReplaced,
    OrderSubmitted,
    PositionUpdated,
    ReconciliationCompleted,
)


def test_event_schema_versions_are_unique() -> None:
    event_types = (
        OrderSubmitted,
        OrderAccepted,
        OrderRejected,
        OrderPartiallyFilled,
        OrderFilled,
        OrderCanceled,
        OrderExpired,
        OrderReplaced,
        PositionUpdated,
        BalanceUpdated,
        BrokerDisconnected,
        BrokerReconnected,
        ReconciliationCompleted,
    )
    versions = [event_type.model_fields["schema_version"].default for event_type in event_types]

    assert len(versions) == len(set(versions))
