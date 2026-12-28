from __future__ import annotations

from typing import Protocol, runtime_checkable

from qsyntheke.research.artifact_ref import ArtifactRef


@runtime_checkable
class ArtifactStore(Protocol):
    def put(self, artifact: ArtifactRef) -> ArtifactRef: ...

    def get(self, artifact_id: str) -> ArtifactRef | None: ...

