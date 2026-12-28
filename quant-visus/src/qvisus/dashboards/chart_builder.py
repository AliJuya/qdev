from __future__ import annotations

from qvisus.components.candlestick import candlestick_component
from qvisus.contracts.market import MarketFrame
from qvisus.contracts.overlays import OverlaySpec
from qvisus.contracts.panels import PanelSpec
from qvisus.core.specs import ComponentSpec


def build_chart(
    *,
    component_id: str,
    market: MarketFrame,
    overlays: tuple[OverlaySpec, ...] = (),
    panels: tuple[PanelSpec, ...] = (),
) -> ComponentSpec:
    return candlestick_component(component_id=component_id, market=market, overlays=overlays, panels=panels)

