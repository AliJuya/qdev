from __future__ import annotations

import pandas as pd

from qmyth.trend.cleanliness import cleanliness_metrics
from qmyth.trend.ema_structure import ema_structure
from qmyth.trend.hold import hold_metrics
from qmyth.trend.pullbacks import pullback_metrics
from qmyth.trend.scoring import cleanliness_score
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def build_continuation_features(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    return pd.concat(
        [
            ema_structure(frame, dataset=dataset),
            hold_metrics(frame, dataset=dataset),
            cleanliness_metrics(frame, dataset=dataset),
            pullback_metrics(frame, dataset=dataset),
            cleanliness_score(frame, dataset=dataset).to_frame(),
        ],
        axis=1,
    )
