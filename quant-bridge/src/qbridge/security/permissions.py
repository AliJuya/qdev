from __future__ import annotations

from pydantic import Field

from qbridge.core.versioning import SchemaTaggedModel, schema_id


class PermissionSet(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("permission_set", 1))
    allow_trade: bool = True
    allow_read: bool = True
    allow_transfer: bool = False
    allow_withdraw: bool = False
