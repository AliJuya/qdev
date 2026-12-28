from __future__ import annotations

from typing import Protocol, runtime_checkable

from qsyntheke.data.data_request import DataRequest
from qsyntheke.data.data_result import DataResult


@runtime_checkable
class DataSource(Protocol):
    def read(self, request: DataRequest) -> DataResult: ...

