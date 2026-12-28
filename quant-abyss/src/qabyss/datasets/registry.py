from __future__ import annotations

from dataclasses import dataclass

from qabyss.datasets.agg_trades import AGG_TRADES_DATASET_SPEC
from qabyss.datasets.base import DatasetSpec
from qabyss.datasets.klines import KLINE_DATASET_SPEC, SUPPORTED_KLINE_INTERVALS


@dataclass(frozen=True)
class DatasetRegistry:
    datasets: dict[str, DatasetSpec]
    aliases: dict[str, str]

    def resolve(self, name: str) -> DatasetSpec:
        normalized = self.aliases.get(name, name)
        try:
            return self.datasets[normalized]
        except KeyError as exc:
            supported = ", ".join(sorted(self.datasets))
            raise ValueError(f"unsupported dataset '{name}'. supported datasets: {supported}") from exc

    def list(self) -> list[str]:
        return sorted(self.datasets)


DATASETS: dict[str, DatasetSpec] = {
    "klines": KLINE_DATASET_SPEC,
    "agg_trades": AGG_TRADES_DATASET_SPEC,
    "trades": DatasetSpec(
        name="trades",
        source_name="trades",
        path_name="trades",
        requires_interval=False,
        description="Raw trade prints.",
        time_column="transact_time",
        default_columns=(),
        supported_columns=(),
        sort_columns=(),
        primary_key=(),
    ),
    "book_ticker": DatasetSpec(
        name="book_ticker",
        source_name="bookTicker",
        path_name="bookTicker",
        requires_interval=False,
        description="Best bid/ask snapshots.",
        time_column="event_time",
        default_columns=(),
        supported_columns=(),
        sort_columns=(),
        primary_key=(),
    ),
    "funding_rate": DatasetSpec(
        name="funding_rate",
        source_name="fundingRate",
        path_name="fundingRate",
        requires_interval=False,
        description="Funding rate history.",
        time_column="funding_time",
        default_columns=(),
        supported_columns=(),
        sort_columns=(),
        primary_key=(),
    ),
}

DATASET_ALIASES = {
    "aggTrades": "agg_trades",
    "aggtrades": "agg_trades",
    "agg_trade": "agg_trades",
    "agg_trades": "agg_trades",
    "bookTicker": "book_ticker",
    "bookticker": "book_ticker",
    "fundingRate": "funding_rate",
    "fundingrate": "funding_rate",
}

_DATASET_REGISTRY = DatasetRegistry(datasets=DATASETS, aliases=DATASET_ALIASES)


def get_dataset_registry() -> DatasetRegistry:
    return _DATASET_REGISTRY


def resolve_dataset(name: str) -> DatasetSpec:
    return _DATASET_REGISTRY.resolve(name)


__all__ = ["DATASET_ALIASES", "DATASETS", "DatasetRegistry", "SUPPORTED_KLINE_INTERVALS", "get_dataset_registry", "resolve_dataset"]
