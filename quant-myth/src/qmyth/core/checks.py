from __future__ import annotations

from typing import Iterable

import pandas as pd
from pandas.api.types import is_datetime64_any_dtype, is_integer_dtype

from qmyth.core.constants import DATASET_REQUIRED_COLUMNS, DATASET_SORT_COLUMNS, DATASET_TIME_COLUMN, SYMBOL_COLUMN
from qmyth.core.errors import DataContractError
from qmyth.core.types import DatasetName


def validate_dataset_name(dataset: str) -> DatasetName:
    if dataset not in DATASET_REQUIRED_COLUMNS:
        raise DataContractError(f"Unsupported dataset: {dataset}")
    return dataset  # type: ignore[return-value]


def require_dataframe(data: object) -> pd.DataFrame:
    if not isinstance(data, pd.DataFrame):
        raise DataContractError(f"Expected pandas.DataFrame, got {type(data)!r}")
    return data


def require_columns(frame: pd.DataFrame, columns: Iterable[str], *, dataset: str) -> None:
    missing = [column for column in columns if column not in frame.columns]
    if missing:
        raise DataContractError(f"Frame for dataset '{dataset}' is missing required columns: {missing}")


def normalize_symbol_values(frame: pd.DataFrame) -> pd.DataFrame:
    if SYMBOL_COLUMN in frame.columns:
        frame[SYMBOL_COLUMN] = frame[SYMBOL_COLUMN].astype("string").str.upper()
    return frame


def normalize_time_column(frame: pd.DataFrame, *, dataset: DatasetName) -> pd.DataFrame:
    time_column = DATASET_TIME_COLUMN[dataset]
    series = frame[time_column]
    if is_integer_dtype(series):
        return frame
    if is_datetime64_any_dtype(series):
        if getattr(series.dt, "tz", None) is None:
            raise DataContractError(f"Column '{time_column}' must be UTC-aware, not tz-naive")
        frame[time_column] = series.dt.tz_convert("UTC")
        return frame
    converted = pd.to_datetime(series, utc=True, errors="raise")
    frame[time_column] = converted
    return frame


def sort_frame(frame: pd.DataFrame, *, dataset: DatasetName) -> pd.DataFrame:
    return frame.sort_values(list(DATASET_SORT_COLUMNS[dataset]), kind="stable").reset_index(drop=True)


def require_unique_index_keys(frame: pd.DataFrame, *, dataset: DatasetName) -> None:
    key_columns = list(DATASET_SORT_COLUMNS[dataset])
    duplicates = frame.duplicated(subset=key_columns, keep=False)
    if duplicates.any():
        duplicate_rows = int(duplicates.sum())
        raise DataContractError(
            f"Frame for dataset '{dataset}' contains duplicate key rows on {key_columns}: {duplicate_rows}"
        )


def require_non_empty_symbol_values(frame: pd.DataFrame) -> None:
    if frame[SYMBOL_COLUMN].isna().any():
        raise DataContractError("Column 'symbol' contains missing values")


def validate_required_dataset_columns(frame: pd.DataFrame, *, dataset: DatasetName) -> None:
    require_columns(frame, DATASET_REQUIRED_COLUMNS[dataset], dataset=dataset)
    require_columns(frame, [SYMBOL_COLUMN, DATASET_TIME_COLUMN[dataset]], dataset=dataset)
