from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from qabyss.provider.gainers import GainerConfig, gainer_snapshot
from qabyss.provider.specs import ExportOutputSpec, RankedDayExportSpec, RankedSnapshotExportSpec


DAY_EXPORT_RANK_COLUMNS = ("rank_timestamp", "gainer_rank", "rank_price_change_pct_24h")


@dataclass(frozen=True)
class ExportedAssetFile:
    symbol: str
    rank: int
    output_path: Path
    row_count: int


@dataclass(frozen=True)
class RankedExportResult:
    view: str
    output_dir: Path
    format: str
    interval: str
    rank_timestamp: str
    manifest_path: Path
    ranking_path: Path
    exported_files: tuple[ExportedAssetFile, ...]

    @property
    def exported_symbol_count(self) -> int:
        return len(self.exported_files)


def export_ranked_day(api, spec: RankedDayExportSpec) -> RankedExportResult:
    output_dir = _prepare_output_dir(spec.output)
    day_start = _normalize_day_start(spec.date)
    day_end = day_start + pd.Timedelta(days=1)
    rank_timestamp = _resolve_rank_timestamp(
        explicit_timestamp=spec.anchor_timestamp,
        interval=spec.rank.interval,
        day_start=day_start,
        day_end=day_end,
    )
    ranking = _rank_snapshot(
        api,
        timestamp=rank_timestamp,
        interval=spec.rank.interval,
        universe=spec.rank.universe,
        symbols=spec.rank.symbols,
        metric=spec.rank.metric,
        top_n=spec.rank.top_n,
        min_coverage_ratio=spec.rank.min_coverage_ratio,
    )

    if ranking.empty:
        ranking_path = _write_ranking_table(ranking, output_dir=output_dir, output=spec.output)
        manifest_path = _write_manifest(
            output_dir=output_dir,
            payload={
                "view": "ranked_day",
                "exchange": api.exchange,
                "market": api.market,
                "interval": spec.read.interval,
                "output_format": spec.output.format,
                "ranking_metric": spec.rank.metric,
                "universe": spec.rank.universe,
                "symbols": list(spec.rank.symbols or []),
                "date": day_start.strftime("%Y-%m-%d"),
                "start": day_start.isoformat(),
                "end": day_end.isoformat(),
                "rank_timestamp": rank_timestamp.isoformat(),
                "generated_at_utc": _utc_now_isoformat(),
                "ranking_path": str(ranking_path),
                "files": [],
            },
        )
        return RankedExportResult(
            view="ranked_day",
            output_dir=output_dir,
            format=spec.output.format,
            interval=spec.read.interval,
            rank_timestamp=rank_timestamp.isoformat(),
            manifest_path=manifest_path,
            ranking_path=ranking_path,
            exported_files=(),
        )

    bars = api.read_klines_many(
        ranking["symbol"].tolist(),
        spec.read.interval,
        start=day_start.isoformat(),
        end=day_end.isoformat(),
        columns=spec.read.columns,
        timestamp_mode=spec.read.timestamp_mode,
        numeric_mode=spec.read.numeric_mode,
    )
    rank_width = _rank_width(len(ranking), spec.output)
    exported_files: list[ExportedAssetFile] = []

    for rank_row in ranking.itertuples(index=False):
        symbol_frame = bars.loc[bars["symbol"] == rank_row.symbol].copy()
        if symbol_frame.empty:
            continue
        symbol_frame["rank_timestamp"] = rank_timestamp
        symbol_frame["gainer_rank"] = int(rank_row.gainer_rank)
        symbol_frame["rank_price_change_pct_24h"] = float(rank_row.price_change_pct_24h)
        output_path = output_dir / f"{int(rank_row.gainer_rank):0{rank_width}d}_{rank_row.symbol}.{_file_extension(spec.output.format)}"
        _write_frame(symbol_frame, output_path, spec.output.format)
        exported_files.append(
            ExportedAssetFile(
                symbol=rank_row.symbol,
                rank=int(rank_row.gainer_rank),
                output_path=output_path,
                row_count=len(symbol_frame),
            )
        )

    ranking_path = _write_ranking_table(ranking, output_dir=output_dir, output=spec.output)
    manifest_path = _write_manifest(
        output_dir=output_dir,
        payload={
            "view": "ranked_day",
            "exchange": api.exchange,
            "market": api.market,
            "interval": spec.read.interval,
            "timestamp_mode": spec.read.timestamp_mode,
            "numeric_mode": spec.read.numeric_mode,
            "output_format": spec.output.format,
            "ranking_metric": spec.rank.metric,
            "universe": spec.rank.universe,
            "symbols": list(spec.rank.symbols or []),
            "top_n": spec.rank.top_n,
            "min_coverage_ratio": spec.rank.min_coverage_ratio,
            "date": day_start.strftime("%Y-%m-%d"),
            "start": day_start.isoformat(),
            "end": day_end.isoformat(),
            "rank_timestamp": rank_timestamp.isoformat(),
            "generated_at_utc": _utc_now_isoformat(),
            "ranking_path": str(ranking_path),
            "files": [
                {
                    "symbol": file.symbol,
                    "rank": file.rank,
                    "row_count": file.row_count,
                    "output_path": str(file.output_path),
                }
                for file in exported_files
            ],
        },
    )
    return RankedExportResult(
        view="ranked_day",
        output_dir=output_dir,
        format=spec.output.format,
        interval=spec.read.interval,
        rank_timestamp=rank_timestamp.isoformat(),
        manifest_path=manifest_path,
        ranking_path=ranking_path,
        exported_files=tuple(exported_files),
    )


def export_ranked_snapshot(api, spec: RankedSnapshotExportSpec) -> RankedExportResult:
    output_dir = _prepare_output_dir(spec.output)
    rank_timestamp = _normalize_utc_timestamp(spec.timestamp)
    ranking = _rank_snapshot(
        api,
        timestamp=rank_timestamp,
        interval=spec.rank.interval,
        universe=spec.rank.universe,
        symbols=spec.rank.symbols,
        metric=spec.rank.metric,
        top_n=spec.rank.top_n,
        min_coverage_ratio=spec.rank.min_coverage_ratio,
    )

    rank_width = _rank_width(len(ranking), spec.output)
    exported_files: list[ExportedAssetFile] = []
    for rank_row in ranking.itertuples(index=False):
        symbol_frame = ranking.loc[ranking["symbol"] == rank_row.symbol].copy()
        output_path = output_dir / f"{int(rank_row.gainer_rank):0{rank_width}d}_{rank_row.symbol}.{_file_extension(spec.output.format)}"
        _write_frame(symbol_frame, output_path, spec.output.format)
        exported_files.append(
            ExportedAssetFile(
                symbol=rank_row.symbol,
                rank=int(rank_row.gainer_rank),
                output_path=output_path,
                row_count=len(symbol_frame),
            )
        )

    ranking_path = _write_ranking_table(ranking, output_dir=output_dir, output=spec.output)
    manifest_path = _write_manifest(
        output_dir=output_dir,
        payload={
            "view": "ranked_snapshot",
            "exchange": api.exchange,
            "market": api.market,
            "interval": spec.rank.interval,
            "output_format": spec.output.format,
            "ranking_metric": spec.rank.metric,
            "universe": spec.rank.universe,
            "symbols": list(spec.rank.symbols or []),
            "top_n": spec.rank.top_n,
            "min_coverage_ratio": spec.rank.min_coverage_ratio,
            "timestamp": rank_timestamp.isoformat(),
            "rank_timestamp": rank_timestamp.isoformat(),
            "generated_at_utc": _utc_now_isoformat(),
            "ranking_path": str(ranking_path),
            "files": [
                {
                    "symbol": file.symbol,
                    "rank": file.rank,
                    "row_count": file.row_count,
                    "output_path": str(file.output_path),
                }
                for file in exported_files
            ],
        },
    )
    return RankedExportResult(
        view="ranked_snapshot",
        output_dir=output_dir,
        format=spec.output.format,
        interval=spec.rank.interval,
        rank_timestamp=rank_timestamp.isoformat(),
        manifest_path=manifest_path,
        ranking_path=ranking_path,
        exported_files=tuple(exported_files),
    )


def _rank_snapshot(
    api,
    *,
    timestamp: pd.Timestamp,
    interval: str,
    universe: str,
    symbols: tuple[str, ...] | None,
    metric: str,
    top_n: int | None,
    min_coverage_ratio: float,
) -> pd.DataFrame:
    if metric != "gainer_24h_pct":
        raise ValueError(f"unsupported rank metric: {metric}")
    ranking = gainer_snapshot(
        api,
        timestamp=timestamp.isoformat(),
        universe=universe,
        symbols=list(symbols) if symbols is not None else None,
        config=GainerConfig(
            interval=interval,
            top_n=top_n,
            min_coverage_ratio=min_coverage_ratio,
        ),
    )
    if ranking.empty:
        return ranking
    ranking = ranking.loc[ranking["gainer_rank"].notna()].copy()
    ranking["gainer_rank"] = ranking["gainer_rank"].astype("Int64")
    ranking = ranking.sort_values(["gainer_rank", "symbol"], na_position="last").reset_index(drop=True)
    return ranking


def _prepare_output_dir(output: ExportOutputSpec) -> Path:
    output_dir = Path(output.output_dir).expanduser().resolve()
    if output_dir.exists():
        if not output_dir.is_dir():
            raise NotADirectoryError(str(output_dir))
        if not output.overwrite and any(output_dir.iterdir()):
            raise FileExistsError(f"output directory is not empty: {output_dir}")
        if output.overwrite and any(output_dir.iterdir()):
            if output_dir.parent == output_dir:
                raise ValueError(f"refusing to clear filesystem root as export output: {output_dir}")
            for child in output_dir.iterdir():
                if child.is_dir():
                    shutil.rmtree(child)
                else:
                    child.unlink()
    else:
        output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def _resolve_rank_timestamp(
    *,
    explicit_timestamp: Any | None,
    interval: str,
    day_start: pd.Timestamp,
    day_end: pd.Timestamp,
) -> pd.Timestamp:
    if explicit_timestamp is not None:
        rank_timestamp = _normalize_utc_timestamp(explicit_timestamp)
        if rank_timestamp < day_start or rank_timestamp >= day_end:
            raise ValueError("anchor_timestamp must fall inside the requested UTC day")
        return rank_timestamp
    return day_end - _interval_to_timedelta(interval)


def _normalize_day_start(value: Any) -> pd.Timestamp:
    return _normalize_utc_timestamp(value).normalize()


def _normalize_utc_timestamp(value: Any) -> pd.Timestamp:
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        return timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC")


def _interval_to_timedelta(interval: str) -> pd.Timedelta:
    value = int(interval[:-1])
    unit = interval[-1]
    if unit == "m":
        return pd.Timedelta(minutes=value)
    if unit == "h":
        return pd.Timedelta(hours=value)
    if unit == "d":
        return pd.Timedelta(days=value)
    raise ValueError(f"unsupported interval for ranked export: {interval}")


def _rank_width(rank_count: int, output: ExportOutputSpec) -> int:
    if output.rank_padding is not None:
        return output.rank_padding
    return max(3, len(str(max(1, rank_count))))


def _write_ranking_table(ranking: pd.DataFrame, *, output_dir: Path, output: ExportOutputSpec) -> Path:
    ranking_path = output_dir / f"_ranking.{_file_extension(output.format)}"
    _write_frame(ranking, ranking_path, output.format)
    return ranking_path


def _write_manifest(*, output_dir: Path, payload: dict[str, Any]) -> Path:
    manifest_path = output_dir / "_manifest.json"
    manifest_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest_path


def _write_frame(frame: pd.DataFrame, path: Path, output_format: str) -> None:
    if output_format == "parquet":
        frame.to_parquet(path, index=False)
        return
    if output_format == "csv":
        frame.to_csv(path, index=False)
        return
    raise ValueError(f"unsupported export format: {output_format}")


def _file_extension(output_format: str) -> str:
    if output_format not in {"parquet", "csv"}:
        raise ValueError(f"unsupported export format: {output_format}")
    return output_format


def _utc_now_isoformat() -> str:
    return pd.Timestamp.now(tz="UTC").isoformat()
