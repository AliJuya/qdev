from __future__ import annotations

from typing import Any

from qbridge.contracts.instruments import (
    InstrumentConstraints,
    InstrumentDefinition,
    InstrumentRef,
    LotSizeFilter,
    MinNotionalFilter,
    PriceFilter,
)
from qbridge.core.enums import OrderType, TimeInForce


SUPPORTED_ORDER_TYPES = {
    "LIMIT": OrderType.LIMIT,
    "MARKET": OrderType.MARKET,
    "STOP": OrderType.STOP,
    "STOP_MARKET": OrderType.STOP_MARKET,
    "TAKE_PROFIT": OrderType.TAKE_PROFIT,
    "TAKE_PROFIT_MARKET": OrderType.TAKE_PROFIT_MARKET,
    "TRAILING_STOP_MARKET": OrderType.TRAILING_STOP_MARKET,
}

SUPPORTED_TIFS = {
    "GTC": TimeInForce.GTC,
    "IOC": TimeInForce.IOC,
    "FOK": TimeInForce.FOK,
    "GTX": TimeInForce.GTX,
    "GTD": TimeInForce.GTD,
}


def map_exchange_info_symbol(payload: dict[str, Any], *, venue: str = "binance_usdm") -> InstrumentDefinition:
    filters = {entry["filterType"]: entry for entry in payload.get("filters", [])}

    price_filter = None
    if "PRICE_FILTER" in filters:
        entry = filters["PRICE_FILTER"]
        price_filter = PriceFilter(
            min_price=entry["minPrice"],
            max_price=entry["maxPrice"],
            tick_size=entry["tickSize"],
        )

    lot_size_filter = None
    if "LOT_SIZE" in filters:
        entry = filters["LOT_SIZE"]
        lot_size_filter = LotSizeFilter(
            min_qty=entry["minQty"],
            max_qty=entry["maxQty"],
            step_size=entry["stepSize"],
        )

    market_lot_size_filter = None
    if "MARKET_LOT_SIZE" in filters:
        entry = filters["MARKET_LOT_SIZE"]
        market_lot_size_filter = LotSizeFilter(
            min_qty=entry["minQty"],
            max_qty=entry["maxQty"],
            step_size=entry["stepSize"],
        )

    min_notional_filter = None
    if "MIN_NOTIONAL" in filters:
        entry = filters["MIN_NOTIONAL"]
        min_notional_filter = MinNotionalFilter(notional=entry["notional"])
    elif "NOTIONAL" in filters:
        entry = filters["NOTIONAL"]
        min_notional_filter = MinNotionalFilter(notional=entry["minNotional"])

    return InstrumentDefinition(
        instrument=InstrumentRef(venue=venue, symbol=payload["symbol"]),
        status=payload["status"],
        base_asset=payload["baseAsset"],
        quote_asset=payload["quoteAsset"],
        margin_asset=payload.get("marginAsset"),
        contract_type=payload.get("contractType"),
        supported_order_types=tuple(
            SUPPORTED_ORDER_TYPES[item] for item in payload.get("orderTypes", []) if item in SUPPORTED_ORDER_TYPES
        ),
        supported_time_in_force=tuple(
            SUPPORTED_TIFS[item] for item in payload.get("timeInForce", []) if item in SUPPORTED_TIFS
        ),
        constraints=InstrumentConstraints(
            price_filter=price_filter,
            lot_size_filter=lot_size_filter,
            market_lot_size_filter=market_lot_size_filter,
            min_notional_filter=min_notional_filter,
            trigger_protect=payload.get("triggerProtect"),
        ),
        raw_metadata=payload,
    )
