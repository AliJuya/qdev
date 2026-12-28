from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.labels.future_return import future_return
from qmyth.labels.time_to_peak import time_to_future_peak
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def rally_start_label(
    data: FrameLike,
    *,
    horizon: int = 12,
    min_future_return: float = 0.05,
    high_column: str = "high",
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    fwd_ret = future_return(frame, horizon=horizon, dataset=dataset)
    time_to_peak = time_to_future_peak(frame, horizon=horizon, high_column=high_column, dataset=dataset)
    label = (fwd_ret >= min_future_return).astype(float)
    return pd.DataFrame(
        {
            f"rally_label_{horizon}": label,
            f"future_return_{horizon}": fwd_ret,
            f"time_to_peak_{horizon}": time_to_peak,
        },
        index=frame.index,
    )
