from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.utils.frame import FrameLike, concat_frames_by_symbol, ensure_pandas_frame


def local_linear_trend(
    data: FrameLike,
    *,
    column: str = "close",
    q_level: float = 1.0,
    q_slope: float = 1.0,
    q_level_slope_cov: float = 0.0,
    r_observation: float = 1.0,
    initial_level_variance: float = 1_000_000.0,
    initial_slope_variance: float = 1_000_000.0,
    epsilon: float = 1e-12,
    dataset: str = "klines",
) -> pd.DataFrame:
    if r_observation <= 0:
        raise ValueError("r_observation must be > 0")
    frame = ensure_pandas_frame(data, dataset=dataset)
    q_matrix = np.array(
        [
            [q_level, q_level_slope_cov],
            [q_level_slope_cov, q_slope],
        ],
        dtype=float,
    )
    if not np.allclose(q_matrix, q_matrix.T):
        raise ValueError("Process covariance must be symmetric")
    if np.any(np.linalg.eigvalsh(q_matrix) < -epsilon):
        raise ValueError("Process covariance must be positive semidefinite")

    def _compute(group: pd.DataFrame) -> pd.DataFrame:
        prices = group[column].astype(float).to_numpy(dtype=float)
        a = np.array([[1.0, 1.0], [0.0, 1.0]], dtype=float)
        h = np.array([[1.0, 0.0]], dtype=float)
        h_t = h.T
        identity = np.eye(2, dtype=float)

        filtered_states = np.zeros((len(prices), 2), dtype=float)
        filtered_covariances = np.zeros((len(prices), 2, 2), dtype=float)
        innovation_series = np.zeros(len(prices), dtype=float)
        innovation_var_series = np.zeros(len(prices), dtype=float)

        x_prev = np.array([float(prices[0]), 0.0], dtype=float)
        p_prev = np.diag([initial_level_variance, initial_slope_variance]).astype(float)

        for idx, price in enumerate(prices):
            if idx == 0:
                x_pred = x_prev.copy()
                p_pred = p_prev.copy()
            else:
                x_pred = a @ filtered_states[idx - 1]
                p_pred = a @ filtered_covariances[idx - 1] @ a.T + q_matrix

            innovation = float(price - (h @ x_pred)[0])
            innovation_var = float((h @ p_pred @ h_t)[0, 0] + r_observation)
            gain = (p_pred @ h_t) / innovation_var
            x_filt = x_pred + gain[:, 0] * innovation
            kh = gain @ h
            p_filt = (identity - kh) @ p_pred @ (identity - kh).T + gain * r_observation @ gain.T
            p_filt = 0.5 * (p_filt + p_filt.T)

            innovation_series[idx] = innovation
            innovation_var_series[idx] = innovation_var
            filtered_states[idx] = x_filt
            filtered_covariances[idx] = p_filt

        slope_var = filtered_covariances[:, 1, 1]
        slope_z = filtered_states[:, 1] / np.sqrt(slope_var + epsilon)
        return pd.DataFrame(
            {
                "kalman_level": filtered_states[:, 0],
                "kalman_slope": filtered_states[:, 1],
                "kalman_slope_variance": slope_var,
                "kalman_slope_z": slope_z,
                "kalman_innovation": innovation_series,
                "kalman_innovation_var": innovation_var_series,
            },
            index=group.index,
        )

    return concat_frames_by_symbol(frame, _compute)
