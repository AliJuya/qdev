from __future__ import annotations

from typing import Any

from pydantic import Field

from qbridge.core.enums import ExecutionPlanStatus, ExecutionStepType, SupportLevel
from qbridge.core.ids import new_prefixed_id
from qbridge.core.invariants import NonEmptyText
from qbridge.core.versioning import SchemaTaggedModel, schema_id
from qbridge.contracts.orders import OrderRequest


class ExecutionStep(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("execution_step", 1))
    step_id: NonEmptyText = Field(default_factory=lambda: new_prefixed_id("step"))
    step_type: ExecutionStepType
    description: NonEmptyText
    support_level: SupportLevel = SupportLevel.NATIVE
    order_request: OrderRequest | None = None
    depends_on: tuple[str, ...] = ()
    metadata: dict[str, Any] = Field(default_factory=dict)


class ExecutionPlan(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("execution_plan", 1))
    plan_id: NonEmptyText = Field(default_factory=lambda: new_prefixed_id("plan"))
    root_intent_id: NonEmptyText
    workflow_name: NonEmptyText | None = None
    status: ExecutionPlanStatus = ExecutionPlanStatus.DRAFT
    steps: tuple[ExecutionStep, ...]
    notes: tuple[str, ...] = ()
