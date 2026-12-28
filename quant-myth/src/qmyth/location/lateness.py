from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.utils.numeric import positive_part


def late_penalty(
    age: int | float | np.ndarray | pd.Series,
    move_atr: int | float | np.ndarray | pd.Series,
    *,
    min_maturity_bars: int = 3,
) -> np.ndarray:
    age_values = np.asarray(age, dtype=float)
    move_values = np.asarray(move_atr, dtype=float)
    return np.where(
        (age_values <= min_maturity_bars) & (move_values <= 2.0),
        0.0,
        (0.03 * (age_values - float(min_maturity_bars))) + (0.05 * positive_part(move_values - 2.0)),
    )
