from __future__ import annotations

from pydantic import Field

from qbridge.core.invariants import ExactDecimal, NonEmptyText, UtcDateTime, UpperSymbol
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class IncomeRecord(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("income_record", 1))
    account_id: NonEmptyText
    venue: NonEmptyText
    asset: NonEmptyText
    income_type: NonEmptyText
    income: ExactDecimal
    symbol: UpperSymbol | None = None
    info: NonEmptyText | None = None
    transaction_id: NonEmptyText
    trade_id: NonEmptyText | None = None
    occurred_at: UtcDateTime = Field(default_factory=utc_now)
