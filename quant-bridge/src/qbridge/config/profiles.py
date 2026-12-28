from __future__ import annotations

from typing import Any

from pydantic import Field

from qbridge.core.invariants import NonEmptyText
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class BrokerProfile(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("broker_profile", 1))
    profile_name: NonEmptyText
    adapter: NonEmptyText
    venue: NonEmptyText
    broker: NonEmptyText
    account_id: NonEmptyText
    options: dict[str, Any] = Field(default_factory=dict)
    credentials_ref: NonEmptyText | None = None
