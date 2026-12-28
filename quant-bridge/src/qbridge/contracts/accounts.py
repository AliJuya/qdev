from __future__ import annotations

from pydantic import Field

from qbridge.core.enums import AccountMode
from qbridge.core.invariants import NonEmptyText, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class AccountRef(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("account_ref", 1))
    account_id: NonEmptyText
    venue: NonEmptyText
    broker: NonEmptyText


class AccountSnapshot(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("account_snapshot", 1))
    account: AccountRef
    mode: AccountMode = AccountMode.ONE_WAY
    can_trade: bool = True
    can_withdraw: bool | None = None
    labels: tuple[str, ...] = ()
    updated_at: UtcDateTime = Field(default_factory=utc_now)
