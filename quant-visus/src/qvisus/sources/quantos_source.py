from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from qvisus.adapters.quantos import QuantOSArtifactAdapter
from qvisus.contracts.runs import RunArtifactSet


@dataclass(slots=True)
class QuantOSRunSource:
    run_dir: Path
    adapter: QuantOSArtifactAdapter

    def snapshot(self) -> RunArtifactSet:
        return self.adapter.load_run(self.run_dir)

