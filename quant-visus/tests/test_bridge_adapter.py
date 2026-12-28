from __future__ import annotations

from decimal import Decimal

from qvisus.adapters.bridge import QuantBridgeAdapter


def test_bridge_adapter_maps_account_state_to_portfolio_snapshot() -> None:
    adapter = QuantBridgeAdapter()
    portfolio = adapter.map_portfolio(
        {
            "account_id": "acct-1",
            "venue": "binance_usdm",
            "total_wallet_balance": "1000",
            "total_margin_balance": "1010",
            "total_unrealized_profit": "10",
            "available_balance": "700",
            "total_initial_margin": "300",
            "positions": [
                {"symbol": "BTCUSDT", "quantity": "1", "mark_price": "100", "notional": "100"},
            ],
        },
        profile_id="profile-1",
        open_orders=[{"id": 1}],
        realized_pnl=Decimal("5"),
    )
    assert portfolio.equity == Decimal("1010")
    assert portfolio.cash == Decimal("1000")
    assert portfolio.open_position_count == 1
    assert portfolio.open_order_count == 1

