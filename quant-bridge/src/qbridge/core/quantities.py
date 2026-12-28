from __future__ import annotations

from decimal import Decimal

from pydantic import Field

from qbridge.core.invariants import ExactDecimal, NonEmptyText
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class QuantityValue(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("quantity_value", 1))
    amount: ExactDecimal
    unit: NonEmptyText | None = None

    def absolute(self) -> "QuantityValue":
        return self.model_copy(update={"amount": abs(self.amount)})

    def is_zero(self) -> bool:
        return self.amount == Decimal("0")
