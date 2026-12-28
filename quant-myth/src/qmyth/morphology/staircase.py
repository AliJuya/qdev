from __future__ import annotations

import pandas as pd

from qmyth.location.range_position import range_position
from qmyth.path.streaks import consecutive_green
from qmyth.trend.ema_structure import ema_structure
from qmyth.trend.pullbacks import pullback_metrics
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import sigmoid


def staircase_score(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    structure = ema_structure(frame, dataset=dataset)
    position = range_position(frame, window=24, dataset=dataset)["pos_in_range_24"].fillna(0.5)
    streak = consecutive_green(frame, dataset=dataset).fillna(0.0)
    pullback = pullback_metrics(frame, dataset=dataset)["pullback_from_peak_atr_24"].fillna(0.0)
    score = (
        0.35 * structure["ema_bull_stack"].fillna(0.0)
        + 0.25 * sigmoid(position - 0.5, k=4.0)
        + 0.20 * sigmoid(streak - 1.0, k=1.0)
        + 0.20 * sigmoid(-pullback, k=1.5)
    )
    return pd.DataFrame(
        {
            "staircase_ema_stack": structure["ema_bull_stack"],
            "staircase_pos_in_range": position,
            "staircase_streak": streak,
            "staircase_pullback_atr": pullback,
            "staircase_score": score,
        },
        index=frame.index,
    )
