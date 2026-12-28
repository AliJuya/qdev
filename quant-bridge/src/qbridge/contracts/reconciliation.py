from __future__ import annotations

from typing import Any

from pydantic import Field

from qbridge.core.enums import ReconciliationStatus
from qbridge.core.ids import new_prefixed_id
from qbridge.core.invariants import NonEmptyText, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class ReconciliationItem(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("reconciliation_item", 1))
    item_id: NonEmptyText = Field(default_factory=lambda: new_prefixed_id("recon-item"))
    domain: NonEmptyText
    key: NonEmptyText
    status: ReconciliationStatus
    local_value: Any | None = None
    remote_value: Any | None = None
    note: NonEmptyText | None = None


class ReconciliationReport(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("reconciliation_report", 1))
    reconciliation_id: NonEmptyText = Field(default_factory=lambda: new_prefixed_id("reconcile"))
    account_id: NonEmptyText
    venue: NonEmptyText
    status: ReconciliationStatus
    items: tuple[ReconciliationItem, ...] = ()
    completed_at: UtcDateTime = Field(default_factory=utc_now)
