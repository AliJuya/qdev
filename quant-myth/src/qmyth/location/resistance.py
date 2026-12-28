from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def resistance_levels(
    data: FrameLike,
    *,
    window: int = 72,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    close = frame["close"].astype(float)
    resistance = frame.groupby("symbol", sort=False)["high"].transform(
        lambda values: values.astype(float).rolling(window, min_periods=max(2, window // 2)).max()
    )
    distance = resistance - close
    return pd.DataFrame(
        {
            f"rolling_resistance_{window}": resistance,
            f"distance_to_resistance_{window}": distance,
            f"distance_to_resistance_pct_{window}": pd.Series(
                safe_divide(distance.to_numpy(dtype=float), close.abs().replace(0.0, pd.NA).to_numpy(dtype=float)),
                index=frame.index,
            ),
        },
        index=frame.index,
    )
