from __future__ import annotations

from pydantic import Field

from qbridge.contracts.positions import PositionSnapshot
from qbridge.core.enums import AccountMode
from qbridge.core.invariants import ExactDecimal, NonEmptyText, UtcDateTime, UpperSymbol
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class AccountAssetSnapshot(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("account_asset_snapshot", 1))
    account_id: NonEmptyText
    venue: NonEmptyText
    asset: NonEmptyText
    wallet_balance: ExactDecimal
    unrealized_profit: ExactDecimal
    margin_balance: ExactDecimal
    maint_margin: ExactDecimal
    initial_margin: ExactDecimal
    position_initial_margin: ExactDecimal
    open_order_initial_margin: ExactDecimal
    cross_wallet_balance: ExactDecimal
    cross_unpnl: ExactDecimal
    available_balance: ExactDecimal
    max_withdraw_amount: ExactDecimal
    updated_at: UtcDateTime = Field(default_factory=utc_now)


class AccountPositionSnapshot(PositionSnapshot):
    schema_version: str = Field(default=schema_id("account_position_snapshot", 1))
    isolated_margin: ExactDecimal | None = None
    isolated_wallet: ExactDecimal | None = None
    notional: ExactDecimal | None = None
    initial_margin: ExactDecimal | None = None
    maint_margin: ExactDecimal | None = None


class AccountStateSnapshot(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("account_state_snapshot", 1))
    account_id: NonEmptyText
    venue: NonEmptyText
    account_mode: AccountMode | None = None
    multi_assets_mode: bool | None = None
    total_initial_margin: ExactDecimal
    total_maint_margin: ExactDecimal
    total_wallet_balance: ExactDecimal
    total_unrealized_profit: ExactDecimal
    total_margin_balance: ExactDecimal
    total_position_initial_margin: ExactDecimal
    total_open_order_initial_margin: ExactDecimal
    total_cross_wallet_balance: ExactDecimal
    total_cross_unpnl: ExactDecimal
    available_balance: ExactDecimal
    max_withdraw_amount: ExactDecimal
    assets: tuple[AccountAssetSnapshot, ...] = ()
    positions: tuple[AccountPositionSnapshot, ...] = ()
    updated_at: UtcDateTime = Field(default_factory=utc_now)


class PositionPnlSnapshot(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("position_pnl_snapshot", 1))
    account_id: NonEmptyText
    venue: NonEmptyText
    symbol: UpperSymbol
    unrealized_pnl: ExactDecimal
    realized_pnl: ExactDecimal | None = None
    updated_at: UtcDateTime = Field(default_factory=utc_now)
