from __future__ import annotations

import pandas as pd

from qmyth.location.resistance import resistance_levels
from qmyth.utils.frame import FrameLike


def supply_overhead(
    data: FrameLike,
    *,
    window: int = 72,
    dataset: str = "klines",
) -> pd.DataFrame:
    resistance = resistance_levels(data, window=window, dataset=dataset)
    output = resistance.rename(
        columns={
            f"rolling_resistance_{window}": f"rolling_supply_{window}",
            f"distance_to_resistance_{window}": f"distance_to_supply_{window}",
            f"distance_to_resistance_pct_{window}": f"distance_to_supply_pct_{window}",
        }
    )
    return output
