from __future__ import annotations

from decimal import Decimal

from pydantic import Field

from qbridge.core.decimal import as_decimal, is_multiple_of_step
from qbridge.core.versioning import SchemaTaggedModel, schema_id
from qbridge.contracts.instruments import InstrumentDefinition
from qbridge.contracts.orders import OrderRequest


class PrecisionValidationResult(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("precision_validation_result", 1))
    valid: bool
    errors: tuple[str, ...] = ()


def _validate_quantity(errors: list[str], quantity: Decimal, minimum: Decimal, maximum: Decimal, step_size: Decimal, label: str) -> None:
    if quantity < minimum:
        errors.append(f"{label} quantity {quantity} is below minimum {minimum}")
    if quantity > maximum:
        errors.append(f"{label} quantity {quantity} is above maximum {maximum}")
    if not is_multiple_of_step(quantity, step_size):
        errors.append(f"{label} quantity {quantity} is not aligned to step size {step_size}")


def validate_order_precision(request: OrderRequest, instrument: InstrumentDefinition) -> PrecisionValidationResult:
    errors: list[str] = []
    constraints = instrument.constraints
    quantity = as_decimal(request.quantity)

    lot_filter = constraints.market_lot_size_filter if request.order_type.value == "market" else constraints.lot_size_filter
    if lot_filter is not None:
        _validate_quantity(
            errors,
            quantity=quantity,
            minimum=as_decimal(lot_filter.min_qty),
            maximum=as_decimal(lot_filter.max_qty),
            step_size=as_decimal(lot_filter.step_size),
            label=request.order_type.value,
        )

    if request.price is not None and constraints.price_filter is not None:
        price = as_decimal(request.price)
        min_price = as_decimal(constraints.price_filter.min_price)
        max_price = as_decimal(constraints.price_filter.max_price)
        tick_size = as_decimal(constraints.price_filter.tick_size)
        if price < min_price:
            errors.append(f"price {price} is below minimum price {min_price}")
        if price > max_price:
            errors.append(f"price {price} is above maximum price {max_price}")
        if not is_multiple_of_step(price, tick_size):
            errors.append(f"price {price} is not aligned to tick size {tick_size}")

    if request.stop_price is not None and constraints.price_filter is not None:
        stop_price = as_decimal(request.stop_price)
        tick_size = as_decimal(constraints.price_filter.tick_size)
        if not is_multiple_of_step(stop_price, tick_size):
            errors.append(f"stop price {stop_price} is not aligned to tick size {tick_size}")

    if constraints.min_notional_filter is not None and request.price is not None:
        notional = quantity * as_decimal(request.price)
        minimum_notional = as_decimal(constraints.min_notional_filter.notional)
        if notional < minimum_notional:
            errors.append(f"notional {notional} is below minimum notional {minimum_notional}")

    return PrecisionValidationResult(valid=not errors, errors=tuple(errors))
