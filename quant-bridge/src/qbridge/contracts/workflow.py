from __future__ import annotations

from pydantic import Field

from qbridge.core.enums import IntentType, WorkflowStatus
from qbridge.core.ids import new_prefixed_id
from qbridge.core.invariants import NonEmptyText, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id
from qbridge.contracts.orders import SubmissionReceipt
from qbridge.contracts.protection import ProtectionSubmissionReceipt


class WorkflowDescriptor(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("workflow_descriptor", 1))
    workflow_name: NonEmptyText
    workflow_version: NonEmptyText = "v1"
    supported_intents: tuple[IntentType, ...] = ()


class WorkflowExecutionState(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("workflow_execution_state", 1))
    workflow_execution_id: NonEmptyText = Field(default_factory=lambda: new_prefixed_id("wf"))
    workflow_name: NonEmptyText
    root_intent_id: NonEmptyText
    plan_id: NonEmptyText
    status: WorkflowStatus = WorkflowStatus.PENDING
    updated_at: UtcDateTime = Field(default_factory=utc_now)


class BracketSubmissionReceipt(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("bracket_submission_receipt", 1))
    workflow_execution_id: NonEmptyText = Field(default_factory=lambda: new_prefixed_id("wf"))
    entry_receipt: SubmissionReceipt
    protection_receipt: ProtectionSubmissionReceipt
