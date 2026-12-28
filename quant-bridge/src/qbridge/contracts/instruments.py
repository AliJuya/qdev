from __future__ import annotations

from typing import Any

from pydantic import Field

from qbridge.core.enums import OrderType, TimeInForce
from qbridge.core.invariants import NonEmptyText, NonNegativeDecimal, PositiveDecimal, UpperSymbol
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class PriceFilter(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("price_filter", 1))
    min_price: PositiveDecimal
    max_price: PositiveDecimal
    tick_size: PositiveDecimal


class LotSizeFilter(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("lot_size_filter", 1))
    min_qty: PositiveDecimal
    max_qty: PositiveDecimal
    step_size: PositiveDecimal


class MinNotionalFilter(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("min_notional_filter", 1))
    notional: PositiveDecimal


class InstrumentConstraints(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("instrument_constraints", 1))
    price_filter: PriceFilter | None = None
    lot_size_filter: LotSizeFilter | None = None
    market_lot_size_filter: LotSizeFilter | None = None
    min_notional_filter: MinNotionalFilter | None = None
    trigger_protect: NonNegativeDecimal | None = None


class InstrumentRef(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("instrument_ref", 1))
    venue: NonEmptyText
    symbol: UpperSymbol


class InstrumentDefinition(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("instrument_definition", 1))
    instrument: InstrumentRef
    status: NonEmptyText
    base_asset: NonEmptyText
    quote_asset: NonEmptyText
    margin_asset: NonEmptyText | None = None
    contract_type: NonEmptyText | None = None
    supported_order_types: tuple[OrderType, ...] = ()
    supported_time_in_force: tuple[TimeInForce, ...] = ()
    constraints: InstrumentConstraints = Field(default_factory=InstrumentConstraints)
    raw_metadata: dict[str, Any] = Field(default_factory=dict)
