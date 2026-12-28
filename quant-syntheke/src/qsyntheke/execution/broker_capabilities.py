from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.core.invariants import NonEmptyText


class BrokerCapabilities(ContractModel):
    schema_name: Literal["qsyntheke.execution.broker_capabilities"] = "qsyntheke.execution.broker_capabilities"
    schema_version: Literal["1.0.0"] = "1.0.0"

    venue: NonEmptyText
    supports_market: bool = True
    supports_limit: bool = True
    supports_cancel: bool = True
    supports_sync_wrapper: bool = True
    supports_partial_fill: bool = False
    supports_reduce_only: bool = False
    supports_post_only: bool = False
    emulated_features: tuple[str, ...] = ()

