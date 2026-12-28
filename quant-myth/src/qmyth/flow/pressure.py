from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, concat_series_by_symbol, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def pressure_features(
    data: FrameLike,
    *,
    window: int = 24,
    short_window: int = 6,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    quote_volume = frame["quote_volume"].astype(float)
    taker_buy_quote_volume = frame["taker_buy_quote_volume"].astype(float)
    aggressive_quote_delta = (2.0 * taker_buy_quote_volume) - quote_volume

    def _rolling_sum(values: pd.Series, rolling_window: int) -> pd.Series:
        return values.astype(float).rolling(rolling_window, min_periods=max(2, rolling_window // 2)).sum()

    net_pressure = concat_series_by_symbol(
        frame.assign(_delta=aggressive_quote_delta, _quote=quote_volume),
        lambda group: pd.Series(
            safe_divide(
                _rolling_sum(group["_delta"], window).to_numpy(dtype=float),
                _rolling_sum(group["_quote"], window).to_numpy(dtype=float),
            ),
            index=group.index,
        )
    )
    cumulative_pressure = concat_series_by_symbol(
        frame.assign(_delta=aggressive_quote_delta, _quote=quote_volume),
        lambda group: pd.Series(
            safe_divide(
                _rolling_sum(group["_delta"], short_window).to_numpy(dtype=float),
                _rolling_sum(group["_quote"], short_window).to_numpy(dtype=float),
            ),
            index=group.index,
        )
    )
    return pd.DataFrame(
        {
            "aggressive_quote_delta": aggressive_quote_delta,
            f"net_taker_pressure_{window}": net_pressure,
            f"cum_taker_pressure_{short_window}": cumulative_pressure,
        },
        index=frame.index,
    )
