from __future__ import annotations

from qvisus.contracts.overlays import Marker, OverlaySpec
from qvisus.contracts.trades import TradeRecord


def trade_overlay(trade: TradeRecord) -> OverlaySpec:
    markers = (
        Marker(ts=trade.entry_ts, label="Entry", value=trade.entry_price, kind="entry", color="#2ec27e"),
        Marker(ts=trade.exit_ts, label="Exit", value=trade.exit_price, kind="exit", color="#ff6b6b"),
    )
    return OverlaySpec(overlay_id=f"trade-{trade.trade_id}", kind="trade_markers", markers=markers)

