from __future__ import annotations

import numpy as np


def sigmoid(values):
    clipped = np.clip(np.asarray(values, dtype=float), -60.0, 60.0)
    return 1.0 / (1.0 + np.exp(-clipped))


def logit(values, *, epsilon: float = 1e-12):
    clipped = np.clip(np.asarray(values, dtype=float), epsilon, 1.0 - epsilon)
    return np.log(clipped / (1.0 - clipped))


def odds_to_probability(values):
    odds = np.asarray(values, dtype=float)
    return odds / (1.0 + odds)


def probability_to_odds(values, *, epsilon: float = 1e-12):
    clipped = np.clip(np.asarray(values, dtype=float), epsilon, 1.0 - epsilon)
    return clipped / (1.0 - clipped)
