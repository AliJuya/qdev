from __future__ import annotations

from qvisus.contracts.market import MarketFrame
from qvisus.contracts.overlays import OverlaySpec
from qvisus.contracts.panels import PanelSpec
from qvisus.core.specs import ComponentSpec


def candlestick_component(
    *,
    component_id: str,
    market: MarketFrame,
    title: str | None = None,
    overlays: tuple[OverlaySpec, ...] = (),
    panels: tuple[PanelSpec, ...] = (),
) -> ComponentSpec:
    return ComponentSpec(
        component_id=component_id,
        kind="candlestick",
        title=title or f"{market.symbol} {market.timeframe}",
        payload={
            "market": market,
            "overlays": overlays,
            "panels": panels,
        },
    )

