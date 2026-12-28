from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence


@dataclass(frozen=True)
class KlineReadSpec:
    interval: str
    columns: tuple[str, ...] | None = None
    timestamp_mode: str = "datetime"
    numeric_mode: str = "float64"


@dataclass(frozen=True)
class RankSpec:
    interval: str = "1m"
    universe: str = "historical_download"
    symbols: tuple[str, ...] | None = None
    metric: str = "gainer_24h_pct"
    top_n: int | None = None
    min_coverage_ratio: float = 0.98

    @classmethod
    def from_inputs(
        cls,
        *,
        interval: str,
        universe: str = "historical_download",
        symbols: Sequence[str] | None = None,
        metric: str = "gainer_24h_pct",
        top_n: int | None = None,
        min_coverage_ratio: float = 0.98,
    ) -> RankSpec:
        normalized_symbols = None if symbols is None else tuple(str(symbol).upper() for symbol in symbols)
        return cls(
            interval=interval,
            universe=universe,
            symbols=normalized_symbols,
            metric=metric,
            top_n=top_n,
            min_coverage_ratio=min_coverage_ratio,
        )


@dataclass(frozen=True)
class ExportOutputSpec:
    output_dir: Path
    format: str = "parquet"
    overwrite: bool = False
    rank_padding: int | None = None


@dataclass(frozen=True)
class RankedDayExportSpec:
    date: Any
    read: KlineReadSpec
    rank: RankSpec
    output: ExportOutputSpec
    anchor_timestamp: Any | None = None


@dataclass(frozen=True)
class RankedSnapshotExportSpec:
    timestamp: Any
    rank: RankSpec
    output: ExportOutputSpec
