from __future__ import annotations

from pydantic import Field

from qbridge.core.invariants import ExactDecimal, NonEmptyText, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class BalanceSnapshot(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("balance_snapshot", 1))
    account_id: NonEmptyText
    venue: NonEmptyText
    asset: NonEmptyText
    wallet_balance: ExactDecimal
    available_balance: ExactDecimal
    cross_wallet_balance: ExactDecimal | None = None
    unrealized_pnl: ExactDecimal | None = None
    updated_at: UtcDateTime = Field(default_factory=utc_now)
