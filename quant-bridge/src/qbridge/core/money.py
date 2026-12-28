from __future__ import annotations

from decimal import Decimal

from pydantic import Field

from qbridge.core.invariants import ExactDecimal, NonEmptyText
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class Money(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("money", 1))
    asset: NonEmptyText
    amount: ExactDecimal

    def is_zero(self) -> bool:
        return self.amount == Decimal("0")
