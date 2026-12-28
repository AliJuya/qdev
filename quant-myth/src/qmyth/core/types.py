from __future__ import annotations

from typing import Literal, TypeAlias

DatasetName: TypeAlias = Literal["klines", "agg_trades"]
ExecutionMode: TypeAlias = Literal["series", "panel", "cross_section", "label", "stateful"]
FrameRole: TypeAlias = Literal["feature", "label", "recipe", "state"]
TimeColumnName: TypeAlias = Literal["open_time", "transact_time"]
