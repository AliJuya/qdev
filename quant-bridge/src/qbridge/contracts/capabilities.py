from __future__ import annotations

from pydantic import Field

from qbridge.core.enums import SupportLevel
from qbridge.core.invariants import NonEmptyText
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class BrokerCapabilities(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("broker_capabilities", 1))
    venue: NonEmptyText
    supports_market: bool = True
    supports_limit: bool = True
    supports_stop_market: bool = False
    supports_stop_limit: bool = False
    supports_take_profit: bool = False
    supports_trailing_stop: bool = False
    supports_bracket_order: bool = False
    supports_oco: bool = False
    supports_reduce_only: bool = False
    supports_post_only: bool = False
    supports_cancel_replace: bool = False
    supports_partial_fill_events: bool = False
    supports_position_mode: bool = False
    supports_subaccounts: bool = False
    emulated_features: tuple[str, ...] = ()

    def support_level(self, feature_name: str) -> SupportLevel:
        native = getattr(self, feature_name, None)
        if native is None:
            raise AttributeError(f"unknown capability field: {feature_name}")
        if native:
            return SupportLevel.NATIVE
        if feature_name.removeprefix("supports_") in self.emulated_features:
            return SupportLevel.EMULATED
        return SupportLevel.UNSUPPORTED
