from __future__ import annotations

import pandas as pd

from qmyth.candles.wick import wick_features
from qmyth.path.concentration import move_concentration
from qmyth.trend.failure import failure_metrics
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import sigmoid


def fake_pump_score(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    wick = wick_features(frame, dataset=dataset)
    concentration = move_concentration(frame, window=12, dataset=dataset)
    failure = failure_metrics(frame, window=12, dataset=dataset)["failure_score_12"].fillna(0.0)
    score = (
        0.30 * sigmoid((wick["upper_wick_ratio"].fillna(0.0) * 3.0) - 1.0, k=1.0)
        + 0.35 * concentration["move_concentration_top1_12"].fillna(0.0)
        + 0.35 * failure
    )
    return pd.DataFrame(
        {
            "fake_pump_upper_wick_ratio": wick["upper_wick_ratio"],
            "fake_pump_move_concentration": concentration["move_concentration_top1_12"],
            "fake_pump_failure_score": failure,
            "fake_pump_score": score,
        },
        index=frame.index,
    )
