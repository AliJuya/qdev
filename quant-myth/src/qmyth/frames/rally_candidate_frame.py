from __future__ import annotations

import pandas as pd

from qmyth.frames.feature_frame import build_core_feature_frame
from qmyth.trend.scoring import ignition_score, rally_imminence_score
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def build_rally_candidate_frame(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    return pd.concat(
        [
            build_core_feature_frame(frame, dataset=dataset),
            rally_imminence_score(frame, dataset=dataset),
            ignition_score(frame, dataset=dataset),
        ],
        axis=1,
    )
