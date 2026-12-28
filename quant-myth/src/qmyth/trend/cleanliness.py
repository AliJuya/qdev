from __future__ import annotations

import pandas as pd

from qmyth.candles.quality import bar_quality, body_non_overlap
from qmyth.path.streaks import consecutive_green
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def cleanliness_metrics(
    data: FrameLike,
    *,
    window: int = 12,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    green = (frame["close"].astype(float) > frame["open"].astype(float)).astype(float)
    bullish_dominance = frame.assign(_green=green).groupby("symbol", sort=False)["_green"].transform(
        lambda values: values.rolling(window, min_periods=max(2, window // 2)).mean()
    )
    streak_fraction = frame.assign(_streak=consecutive_green(frame, dataset=dataset)).groupby("symbol", sort=False)["_streak"].transform(
        lambda values: values.rolling(window, min_periods=max(2, window // 2)).max() / float(window)
    )
    quality = frame.assign(_quality=bar_quality(frame, dataset=dataset)).groupby("symbol", sort=False)["_quality"].transform(
        lambda values: values.rolling(window, min_periods=max(2, window // 2)).mean()
    )
    non_overlap = body_non_overlap(frame, dataset=dataset, window=window)
    score = (0.30 * bullish_dominance) + (0.15 * streak_fraction) + (0.25 * quality) + (0.30 * non_overlap)
    return pd.DataFrame(
        {
            f"bullish_dominance_{window}": bullish_dominance,
            f"bullish_streak_fraction_{window}": streak_fraction,
            f"bar_quality_mean_{window}": quality,
            f"body_non_overlap_{window}": non_overlap,
            f"cleanliness_score_{window}": score,
        },
        index=frame.index,
    )
