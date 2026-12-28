from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.indicators.true_range import true_range
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def atr(
    data: FrameLike,
    *,
    period: int = 14,
    method: str = "wilder",
    normalize_by: str | None = None,
    close_column: str = "close",
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    if period <= 0:
        raise ValueError("period must be > 0")
    frame = ensure_pandas_frame(data, dataset=dataset)
    tr = true_range(frame, close_column=close_column, dataset=dataset)

    def _rolling_mean(values: pd.Series) -> pd.Series:
        return values.astype(float).rolling(period, min_periods=max(2, period // 2)).mean()

    def _wilder(values: pd.Series) -> pd.Series:
        series = values.astype(float).reset_index(drop=True)
        if series.empty:
            return pd.Series(dtype=float, index=values.index)
        output_values = np.empty(len(series), dtype=float)
        first_window = min(period, len(series))
        output_values[:first_window] = series.iloc[:first_window].expanding(min_periods=1).mean().to_numpy()
        for idx in range(first_window, len(series)):
            output_values[idx] = (((period - 1) * output_values[idx - 1]) + float(series.iloc[idx])) / float(period)
        return pd.Series(output_values, index=values.index)

    if method == "wilder":
        series = frame.assign(_tr=tr).groupby("symbol", sort=False)["_tr"].transform(_wilder)
    elif method == "mean":
        series = frame.assign(_tr=tr).groupby("symbol", sort=False)["_tr"].transform(_rolling_mean)
    else:
        raise ValueError("method must be one of {'wilder', 'mean'}")

    if normalize_by is None:
        pass
    elif normalize_by == "close":
        series = pd.Series(
            safe_divide(series.to_numpy(dtype=float), frame[close_column].to_numpy(dtype=float)),
            index=frame.index,
        )
    else:
        raise ValueError("normalize_by must be None or 'close'")

    series.name = output or (f"atr_{period}" if normalize_by is None else f"atr_{period}_pct")
    return series


def atr_frame(
    data: FrameLike,
    *,
    periods: tuple[int, ...] | list[int] = (14,),
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    columns: dict[str, pd.Series] = {}
    for period in periods:
        columns[f"atr_{period}"] = atr(frame, period=period, dataset=dataset)
        columns[f"atr_{period}_pct"] = atr(frame, period=period, dataset=dataset, normalize_by="close")
    return pd.DataFrame(columns, index=frame.index)
