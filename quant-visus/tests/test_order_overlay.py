from __future__ import annotations

from qvisus.adapters.bridge import QuantBridgeAdapter


def test_order_mapping_keeps_visual_fields_only() -> None:
    snapshot = QuantBridgeAdapter().map_order(
        {
            "account_id": "acct-1",
            "side": "BUY",
            "order_type": "LIMIT",
            "status": "OPEN",
            "quantity": "1",
            "executed_quantity": "0",
            "remaining_quantity": "1",
            "price": "100",
            "reference": {
                "order_id": "ORD-1",
                "client_order_id": "CID-1",
                "venue": "binance_usdm",
                "symbol": "BTCUSDT",
            },
        },
        profile_id="binance_usdm_main",
    )
    assert snapshot.client_order_id == "CID-1"
    assert snapshot.symbol == "BTCUSDT"
    assert snapshot.venue == "binance_usdm"

