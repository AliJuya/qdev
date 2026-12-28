from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import pyarrow as pa

from qabyss.core.request import DataOutput, DataRequest


@dataclass
class DataScanResult:
    request: DataRequest
    dataset_name: str
    table: pa.Table
    metadata: dict[str, Any]
    pandas_collector: Callable[[pa.Table, dict[str, Any], DataRequest], Any]

    def collect(self, output: DataOutput | None = None):
        target_output = self.request.output if output is None else output
        if target_output == "arrow":
            return self.to_arrow()
        if target_output == "pandas":
            return self.to_pandas()
        raise ValueError(f"unsupported collect output: {target_output}")

    def to_arrow(self) -> pa.Table:
        return self.table

    def to_pandas(self):
        return self.pandas_collector(self.table, self.metadata, self.request)
