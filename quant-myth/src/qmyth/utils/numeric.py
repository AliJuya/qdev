from __future__ import annotations

import numpy as np
import pandas as pd


def safe_divide(numerator, denominator, *, fill_value: float = np.nan):
    numerator_values = np.asarray(numerator, dtype=float)
    denominator_values = np.asarray(denominator, dtype=float)
    output = np.full(np.broadcast_shapes(numerator_values.shape, denominator_values.shape), fill_value, dtype=float)
    np.divide(numerator_values, denominator_values, out=output, where=denominator_values != 0)
    return output


def rolling_zscore(
    values: pd.Series | np.ndarray | list[float],
    window: int,
    *,
    min_periods: int | None = None,
    ddof: int = 1,
) -> pd.Series:
    if window <= 1:
        raise ValueError("window must be > 1")
    series = pd.Series(values, copy=False, dtype=float)
    resolved_min_periods = max(2, window // 2) if min_periods is None else min_periods
    mean = series.rolling(window, min_periods=resolved_min_periods).mean()
    std = series.rolling(window, min_periods=resolved_min_periods).std(ddof=ddof).replace(0.0, np.nan)
    return (series - mean) / std


def sigmoid(values, *, k: float = 1.0):
    clipped = np.clip(k * np.asarray(values, dtype=float), -60.0, 60.0)
    return 1.0 / (1.0 + np.exp(-clipped))


def clip01(values):
    return np.clip(np.asarray(values, dtype=float), 0.0, 1.0)


def positive_part(values):
    return np.maximum(np.asarray(values, dtype=float), 0.0)


def consecutive_true(mask: pd.Series | np.ndarray | list[bool]) -> pd.Series:
    values = np.asarray(mask, dtype=bool)
    output = np.zeros(len(values), dtype=int)
    current = 0
    for idx, value in enumerate(values):
        if value:
            current += 1
        else:
            current = 0
        output[idx] = current
    return pd.Series(output)
