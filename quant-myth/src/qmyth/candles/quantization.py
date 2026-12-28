from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.utils.frame import FrameLike, concat_frames_by_symbol, ensure_pandas_frame


def quantization_metrics(
    data: FrameLike,
    *,
    window: int,
    dataset: str = "klines",
) -> pd.DataFrame:
    if window <= 1:
        raise ValueError("window must be > 1")
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(group: pd.DataFrame) -> pd.DataFrame:
        open_ = group["open"].astype(float).to_numpy(dtype=float)
        high = group["high"].astype(float).to_numpy(dtype=float)
        low = group["low"].astype(float).to_numpy(dtype=float)
        close = group["close"].astype(float).to_numpy(dtype=float)
        close_unique_ratio = np.full(len(group), np.nan, dtype=float)
        all_unique_ratio = np.full(len(group), np.nan, dtype=float)
        same_close_share = np.full(len(group), np.nan, dtype=float)

        for idx in range(window - 1, len(group)):
            left = idx - window + 1
            close_window = close[left : idx + 1]
            close_unique_ratio[idx] = float(np.unique(close_window).size / max(1, close_window.size))
            all_prices = np.concatenate((open_[left : idx + 1], high[left : idx + 1], low[left : idx + 1], close_window))
            all_unique_ratio[idx] = float(np.unique(all_prices).size / max(1, all_prices.size))
            if close_window.size <= 1:
                same_close_share[idx] = 0.0
            else:
                same_close_share[idx] = float(np.mean(np.diff(close_window) == 0.0))

        return pd.DataFrame(
            {
                f"close_unique_ratio_{window}": close_unique_ratio,
                f"all_price_unique_ratio_{window}": all_unique_ratio,
                f"same_close_share_{window}": same_close_share,
            },
            index=group.index,
        )

    return concat_frames_by_symbol(frame, _compute)
