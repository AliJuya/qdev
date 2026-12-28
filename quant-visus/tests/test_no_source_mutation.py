from __future__ import annotations

from qvisus.adapters.bridge import QuantBridgeAdapter


def test_bridge_adapter_does_not_share_metadata_dicts() -> None:
    raw = {
        "account_id": "acct-1",
        "side": "BUY",
        "order_type": "LIMIT",
        "status": "OPEN",
        "quantity": "1",
        "executed_quantity": "0",
        "remaining_quantity": "1",
        "price": "100",
        "metadata": {"tag": "entry"},
        "reference": {
            "order_id": "ORD-1",
            "client_order_id": "CID-1",
            "venue": "binance_usdm",
            "symbol": "BTCUSDT",
        },
    }
    snapshot = QuantBridgeAdapter().map_order(raw, profile_id="profile-1")
    raw["metadata"]["tag"] = "mutated"
    assert snapshot.metadata["tag"] == "entry"

