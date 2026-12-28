from __future__ import annotations

import numpy as np


def ols_fit(y: np.ndarray) -> dict[str, float]:
    values = np.asarray(y, dtype=float)
    if values.ndim != 1:
        raise ValueError("y must be 1-dimensional")
    if values.size < 2:
        raise ValueError("y must contain at least two points")

    x = np.arange(values.size, dtype=float)
    x_centered = x - float(x.mean())
    y_centered = values - float(values.mean())
    ss_xx = float(np.dot(x_centered, x_centered))
    if ss_xx == 0.0:
        raise ValueError("Cannot fit OLS on a degenerate x-axis")

    slope = float(np.dot(x_centered, y_centered) / ss_xx)
    intercept = float(values.mean() - (slope * x.mean()))
    fitted = intercept + (slope * x)
    ss_res = float(np.square(values - fitted).sum())
    ss_tot = float(np.square(y_centered).sum())
    r2 = 1.0 if ss_tot == 0.0 else max(0.0, min(1.0, 1.0 - (ss_res / ss_tot)))
    return {
        "slope": slope,
        "intercept": intercept,
        "r2": r2,
    }
