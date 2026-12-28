from __future__ import annotations

import pandas as pd

from qmyth.path.returns import log_return
from qmyth.volatility.realized import realized_volatility
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def compression_features(
    data: FrameLike,
    *,
    short_window: int = 24,
    long_window: int = 72,
    column: str = "close",
    dataset: str = "klines",
    epsilon: float = 1e-12,
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    high = frame["high"].astype(float)
    low = frame["low"].astype(float)
    close = frame[column].astype(float)
    hl_range_pct = pd.Series(safe_divide((high - low).to_numpy(dtype=float), close.abs().clip(lower=epsilon).to_numpy(dtype=float)), index=frame.index)
    range_mean = frame.assign(_range=hl_range_pct).groupby("symbol", sort=False)["_range"].transform(
        lambda values: values.astype(float).rolling(short_window, min_periods=max(2, short_window // 2)).mean()
    )
    range_compression = pd.Series(safe_divide(hl_range_pct.to_numpy(dtype=float), range_mean.to_numpy(dtype=float)), index=frame.index)

    rv_short = realized_volatility(frame, window=short_window, column=column, dataset=dataset)
    rv_long = realized_volatility(frame, window=long_window, column=column, dataset=dataset)
    vol_ratio = pd.Series(safe_divide(rv_short.to_numpy(dtype=float), rv_long.to_numpy(dtype=float)), index=frame.index)

    rolling_mean = frame.groupby("symbol", sort=False)[column].transform(
        lambda values: values.astype(float).rolling(short_window, min_periods=max(2, short_window // 2)).mean()
    )
    rolling_std = frame.groupby("symbol", sort=False)[column].transform(
        lambda values: values.astype(float).rolling(short_window, min_periods=max(2, short_window // 2)).std()
    )
    bollinger_width = pd.Series(
        safe_divide((4.0 * rolling_std).to_numpy(dtype=float), rolling_mean.abs().clip(lower=epsilon).to_numpy(dtype=float)),
        index=frame.index,
    )

    return pd.DataFrame(
        {
            f"hl_range_pct": hl_range_pct,
            f"range_compression_{short_window}": range_compression,
            f"rv_{short_window}": rv_short,
            f"rv_{long_window}": rv_long,
            f"vol_ratio_{short_window}_{long_window}": vol_ratio,
            f"bb_width_{short_window}": bollinger_width,
        },
        index=frame.index,
    )
