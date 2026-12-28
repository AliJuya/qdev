from __future__ import annotations

from pydantic import Field, SecretStr

from qbridge.core.invariants import NonEmptyText
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class ResolvedCredentials(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("resolved_credentials", 1))
    credential_id: NonEmptyText
    api_key: SecretStr
    api_secret: SecretStr
    passphrase: SecretStr | None = None
