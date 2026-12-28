from __future__ import annotations

from typing import Callable, TypeAlias

import pandas as pd

from qmyth.core.constants import SYMBOL_COLUMN
from qmyth.core.contracts import FeatureContext, FeatureFrame, coerce_feature_frame
from qmyth.core.types import DatasetName

FrameLike: TypeAlias = FeatureFrame | pd.DataFrame


def ensure_feature_frame(
    data: FrameLike,
    *,
    dataset: DatasetName = "klines",
    context: FeatureContext | None = None,
) -> FeatureFrame:
    if isinstance(data, FeatureFrame):
        return data
    return coerce_feature_frame(data, dataset=dataset, context=context)


def ensure_pandas_frame(
    data: FrameLike,
    *,
    dataset: DatasetName = "klines",
    context: FeatureContext | None = None,
) -> pd.DataFrame:
    return ensure_feature_frame(data, dataset=dataset, context=context).data


def by_symbol(frame: pd.DataFrame):
    return frame.groupby(SYMBOL_COLUMN, sort=False, group_keys=False)


def transform_by_symbol(
    frame: pd.DataFrame,
    column: str,
    func: Callable[[pd.Series], pd.Series],
) -> pd.Series:
    return by_symbol(frame)[column].transform(func)


def concat_series_by_symbol(
    frame: pd.DataFrame,
    builder: Callable[[pd.DataFrame], pd.Series],
) -> pd.Series:
    parts: list[pd.Series] = []
    for _, group in by_symbol(frame):
        part = builder(group)
        parts.append(part)
    if not parts:
        return pd.Series(dtype=float)
    return pd.concat(parts).sort_index()


def concat_frames_by_symbol(
    frame: pd.DataFrame,
    builder: Callable[[pd.DataFrame], pd.DataFrame],
) -> pd.DataFrame:
    parts: list[pd.DataFrame] = []
    for _, group in by_symbol(frame):
        parts.append(builder(group))
    if not parts:
        return pd.DataFrame(index=frame.index)
    return pd.concat(parts).sort_index()
