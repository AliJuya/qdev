from datetime import datetime, timezone

from qbridge.core.ids import ClientOrderIdFactory


def test_client_order_id_factory_is_sequence_stable_per_key() -> None:
    factory = ClientOrderIdFactory(system="quantos")
    created_at = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

    first = factory.next_id(strategy_id="rally_alpha_v1", venue="binance_usdm", symbol="ethusdt", created_at=created_at)
    second = factory.next_id(strategy_id="rally_alpha_v1", venue="binance_usdm", symbol="ethusdt", created_at=created_at)

    assert first.endswith("-000001")
    assert second.endswith("-000002")
    assert "ETHUSDT" in first
