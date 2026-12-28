from __future__ import annotations

from qbridge.contracts.workflow import WorkflowDescriptor


class WorkflowRegistry:
    def __init__(self) -> None:
        self._workflows: dict[str, WorkflowDescriptor] = {}

    def put(self, descriptor: WorkflowDescriptor) -> None:
        self._workflows[descriptor.workflow_name] = descriptor

    def get(self, workflow_name: str) -> WorkflowDescriptor | None:
        return self._workflows.get(workflow_name)
