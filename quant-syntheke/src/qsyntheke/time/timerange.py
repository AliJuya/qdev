from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from qsyntheke.core.base import ContractModel
from qsyntheke.time.timestamp import UtcDateTime


class TimeRange(ContractModel):
    schema_name: Literal["qsyntheke.time.timerange"] = "qsyntheke.time.timerange"
    schema_version: Literal["1.0.0"] = "1.0.0"

    start: UtcDateTime
    end: UtcDateTime

    @model_validator(mode="after")
    def validate_bounds(self) -> "TimeRange":
        if self.end <= self.start:
            raise ValueError("time range end must be greater than start")
        return self

