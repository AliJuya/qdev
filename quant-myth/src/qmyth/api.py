from __future__ import annotations

from typing import Sequence

import pandas as pd

from qmyth.adapters.abyss import AbyssFrameSource
from qmyth.core.contracts import FeatureContext, FeatureFrame, coerce_feature_frame
from qmyth.core.types import DatasetName


class QuantMythAPI:
    def __init__(self, frame_source: AbyssFrameSource | None = None) -> None:
        self.frame_source = frame_source

    @classmethod
    def from_abyss(
        cls,
        abyss_api: object | None = None,
        *,
        data_root: str | None = None,
        exchange: str = "binance",
        market: str = "usdm_futures",
        qabyss_repo: str | None = None,
    ) -> QuantMythAPI:
        return cls(
            frame_source=AbyssFrameSource(
                abyss_api=abyss_api,
                data_root=data_root,
                exchange=exchange,
                market=market,
                qabyss_repo=qabyss_repo,
            )
        )

    def coerce(
        self,
        data: pd.DataFrame,
        *,
        dataset: DatasetName,
        context: FeatureContext | None = None,
    ) -> FeatureFrame:
        return coerce_feature_frame(data, dataset=dataset, context=context)

    def read_klines(
        self,
        symbols: str | Sequence[str],
        interval: str,
        *,
        start: object | None = None,
        end: object | None = None,
        columns: Sequence[str] | None = None,
    ) -> FeatureFrame:
        return self._require_source().read_klines(
            symbols=symbols,
            interval=interval,
            start=start,
            end=end,
            columns=columns,
        )

    def read_agg_trades(
        self,
        symbols: str | Sequence[str],
        *,
        start: object | None = None,
        end: object | None = None,
        columns: Sequence[str] | None = None,
    ) -> FeatureFrame:
        return self._require_source().read_agg_trades(
            symbols=symbols,
            start=start,
            end=end,
            columns=columns,
        )

    def _require_source(self) -> AbyssFrameSource:
        if self.frame_source is None:
            raise ValueError("QuantMythAPI has no frame source; initialize it with QuantMythAPI.from_abyss(...)")
        return self.frame_source
