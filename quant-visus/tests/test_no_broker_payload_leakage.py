from __future__ import annotations

import pytest

from qvisus.adapters.bridge import QuantBridgeAdapter
from qvisus.core.errors import ContractError


def test_bridge_adapter_rejects_raw_payload_leakage() -> None:
    with pytest.raises(ContractError):
        QuantBridgeAdapter().map_order(
            {
                "account_id": "acct-1",
                "side": "BUY",
                "order_type": "LIMIT",
                "status": "OPEN",
                "quantity": "1",
                "executed_quantity": "0",
                "remaining_quantity": "1",
                "price": "100",
                "metadata": {"raw_payload": {"order": "native"}},
                "reference": {
                    "order_id": "ORD-1",
                    "client_order_id": "CID-1",
                    "venue": "binance_usdm",
                    "symbol": "BTCUSDT",
                },
            },
            profile_id="profile-1",
        )
