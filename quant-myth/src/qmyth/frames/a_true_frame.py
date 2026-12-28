from __future__ import annotations

import pandas as pd

from qmyth.frames.anchor_features import build_anchor_features
from qmyth.frames.continuation_features import build_continuation_features
from qmyth.frames.rally_candidate_frame import build_rally_candidate_frame
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def build_a_true_frame(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    return pd.concat(
        [
            build_anchor_features(frame, dataset=dataset),
            build_continuation_features(frame, dataset=dataset),
            build_rally_candidate_frame(frame, dataset=dataset),
        ],
        axis=1,
    )
