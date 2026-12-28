from __future__ import annotations

import pandas as pd

from qmyth.location.range_position import range_position
from qmyth.trend.anchors import bearish_anchor_candidates
from qmyth.trend.ema_structure import ema_structure
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def build_anchor_features(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    return pd.concat(
        [
            bearish_anchor_candidates(frame, dataset=dataset).to_frame(),
            ema_structure(frame, dataset=dataset),
            range_position(frame, dataset=dataset),
        ],
        axis=1,
    )
