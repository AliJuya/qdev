from __future__ import annotations

from pydantic import Field

from qbridge.core.ids import new_prefixed_id
from qbridge.core.invariants import NonEmptyText, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class TraceContext(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("trace_context", 1))
    correlation_id: NonEmptyText = Field(default_factory=lambda: new_prefixed_id("corr"))
    causation_id: NonEmptyText | None = None
    source_system: NonEmptyText = "QuantBridge"
    created_at: UtcDateTime = Field(default_factory=utc_now)


class ExecutionContext(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("execution_context", 1))
    trace: TraceContext = Field(default_factory=TraceContext)
    request_id: NonEmptyText = Field(default_factory=lambda: new_prefixed_id("req"))
    operator: NonEmptyText | None = None
