from __future__ import annotations

import asyncio
import json
import time
from urllib.request import urlopen

from qvisus.api import create_live_dashboard_server
from qvisus.api import render_open_positions_from_bridge


class DummyBridge:
    async def connect(self):
        return None

    async def disconnect(self):
        return None

    async def get_account_state(self):
        return {
            "account_id": "acct-1",
            "venue": "binance_usdm",
            "total_wallet_balance": "1000",
            "total_margin_balance": "1015",
            "total_unrealized_profit": "15",
            "available_balance": "700",
            "total_initial_margin": "300",
            "positions": [
                {
                    "account_id": "acct-1",
                    "venue": "binance_usdm",
                    "symbol": "BTCUSDT",
                    "position_side": "LONG",
                    "quantity": "0.25",
                    "entry_price": "64000",
                    "mark_price": "64600",
                    "notional": "16150",
                    "unrealized_pnl": "150",
                    "leverage": "5",
                }
            ],
        }

    async def get_open_orders(self):
        return []

    async def get_positions(self):
        return [
            {
                "account_id": "acct-1",
                "venue": "binance_usdm",
                "symbol": "BTCUSDT",
                "position_side": "LONG",
                "quantity": "0.25",
                "entry_price": "64000",
                "mark_price": "64600",
                "notional": "16150",
                "unrealized_pnl": "150",
                "leverage": "5",
            }
        ]

    async def events(self):
        if False:
            yield None


def test_render_open_positions_from_bridge_returns_html() -> None:
    html = asyncio.run(
        render_open_positions_from_bridge(
            bridge=DummyBridge(),
            profile="binance_usdm_main",
        )
    )
    assert "Open Positions: binance_usdm_main" in html
    assert "BTCUSDT" in html
    assert "64600.00" in html


def test_live_server_serves_streaming_positions_page() -> None:
    server = create_live_dashboard_server(
        "binance_usdm_main",
        bridge=DummyBridge(),
        host="127.0.0.1",
        port=0,
        poll_interval=0.05,
        auto_open_browser=False,
    )
    server.start()
    try:
        deadline = time.time() + 3.0
        payload = None
        while time.time() < deadline:
            with urlopen(f"http://127.0.0.1:{server.bound_port}/api/state", timeout=2.0) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if payload["summary"]["open_positions"] == 1:
                break
            time.sleep(0.05)
        assert payload is not None
        assert payload["summary"]["open_positions"] == 1
        with urlopen(f"http://127.0.0.1:{server.bound_port}/", timeout=2.0) as response:
            page = response.read().decode("utf-8")
        assert "QuantVisus Live" in page
        assert "Open Positions" in page
        assert "EventSource" in page
    finally:
        server.stop()
