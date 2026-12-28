from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.core.enums import OrderStatus
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.execution.fill import Fill


class SubmissionReceipt(ContractModel):
    schema_name: Literal["qsyntheke.execution.submission_receipt"] = "qsyntheke.execution.submission_receipt"
    schema_version: Literal["1.0.0"] = "1.0.0"

    intent_id: NonEmptyText
    accepted: bool
    order_id: NonEmptyText | None = None
    status: OrderStatus | None = None
    message: str | None = None
    fill: Fill | None = None

