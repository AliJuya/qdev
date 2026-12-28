from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from qabyss.config.settings import normalize_market
from qabyss.utils.paths import (
    symbol_metadata_path,
    symbol_metadata_snapshot_path,
    symbol_root,
)

MONTH_SUFFIX_RE = re.compile(r"-(?P<year>\d{4})-(?P<month>\d{2})$")
SYMBOL_METADATA_SCOPE_UNIVERSE = "historical_download_universe"


def _now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _empty_symbol_metadata(symbol: str, exchange: str, market: str) -> dict[str, Any]:
    return {
        "exchange": exchange,
        "market": normalize_market(market),
        "symbol": symbol.upper(),
        "pair": None,
        "baseAsset": None,
        "quoteAsset": None,
        "marginAsset": None,
        "current_exchange_info_present": False,
        "current_status": None,
        "contractType": None,
        "onboardDate": None,
        "deliveryDate": None,
        "underlyingType": None,
        "underlyingSubType": [],
        "pricePrecision": None,
        "quantityPrecision": None,
        "filters": [],
        "orderTypes": [],
        "timeInForce": [],
        "archive_present": False,
        "archive_path_prefix": None,
        "is_active": False,
        "is_pending": False,
        "is_settling": False,
        "is_removed_or_delisted": False,
        "universe_memberships": [],
        "metadata_as_of_date": None,
        "metadata_last_updated_at_utc": None,
        "source_exchange_info_date": None,
        "data_state_last_updated_at_utc": None,
        "data_coverage": {
            "has_local_data": False,
            "datasets_present": [],
            "latest_raw_month": None,
            "latest_extracted_month": None,
            "latest_parquet_month": None,
            "latest_data_timestamp": None,
            "latest_data_timestamp_field": None,
            "latest_data_dataset": None,
            "latest_data_interval": None,
        },
        "local_datasets": {},
    }


def _latest_month_from_files(paths: list[Path]) -> tuple[int, int] | None:
    months: list[tuple[int, int]] = []
    for path in paths:
        match = MONTH_SUFFIX_RE.search(path.stem)
        if match is None:
            continue
        months.append((int(match.group("year")), int(match.group("month"))))
    if not months:
        return None
    return max(months)


def _format_month(month: tuple[int, int] | None) -> str | None:
    if month is None:
        return None
    return f"{month[0]:04d}-{month[1]:02d}"


def _dataset_interval_state(
    interval_root: Path, dataset: str, interval: str | None
) -> dict[str, Any]:
    raw_dir = interval_root / "raw"
    extracted_dir = interval_root / "extracted"
    parquet_dir = interval_root / "parquet"

    raw_files = (
        sorted(path for path in raw_dir.glob("*.zip")) if raw_dir.exists() else []
    )
    extracted_files = (
        sorted(path for path in extracted_dir.glob("*.csv"))
        if extracted_dir.exists()
        else []
    )
    parquet_files = (
        sorted(path for path in parquet_dir.glob("*/*.parquet"))
        if parquet_dir.exists()
        else []
    )

    latest_raw = _latest_month_from_files(raw_files)
    latest_extracted = _latest_month_from_files(extracted_files)
    latest_parquet = None
    if parquet_files:
        parquet_months = [
            (int(path.parent.name), int(path.stem))
            for path in parquet_files
            if path.parent.name.isdigit() and path.stem.isdigit()
        ]
        latest_parquet = max(parquet_months) if parquet_months else None

    state: dict[str, Any] = {
        "dataset": dataset,
        "interval": interval,
        "raw_month_count": len(raw_files),
        "latest_raw_month": _format_month(latest_raw),
        "extracted_month_count": len(extracted_files),
        "latest_extracted_month": _format_month(latest_extracted),
        "parquet_month_count": len(parquet_files),
        "latest_parquet_month": _format_month(latest_parquet),
    }

    if dataset == "klines" and latest_parquet is not None:
        latest_parquet_path = (
            parquet_dir
            / f"{latest_parquet[0]:04d}"
            / f"{latest_parquet[1]:02d}.parquet"
        )
        if latest_parquet_path.exists():
            metadata = pq.read_metadata(latest_parquet_path)
            schema_meta = metadata.schema.to_arrow_schema().metadata or {}
            state["latest_kline_open_time"] = _decode_int(
                schema_meta.get(b"qabyss.open_time_max")
            )
            state["latest_kline_close_time"] = _decode_int(
                schema_meta.get(b"qabyss.close_time_max")
            )
            time_column = _decode_text(schema_meta.get(b"qabyss.time_column"))
            time_min = _decode_int(schema_meta.get(b"qabyss.time_min"))
            time_max = _decode_int(schema_meta.get(b"qabyss.time_max"))
            if time_column is not None:
                state["latest_time_column"] = time_column
            if time_min is not None:
                state["latest_time_min"] = time_min
            if time_max is not None:
                state["latest_time_max"] = time_max
    elif latest_parquet is not None:
        latest_parquet_path = (
            parquet_dir
            / f"{latest_parquet[0]:04d}"
            / f"{latest_parquet[1]:02d}.parquet"
        )
        if latest_parquet_path.exists():
            metadata = pq.read_metadata(latest_parquet_path)
            schema_meta = metadata.schema.to_arrow_schema().metadata or {}
            time_column = _decode_text(schema_meta.get(b"qabyss.time_column"))
            time_min = _decode_int(schema_meta.get(b"qabyss.time_min"))
            time_max = _decode_int(schema_meta.get(b"qabyss.time_max"))
            if time_column is not None:
                state["latest_time_column"] = time_column
            if time_min is not None:
                state["latest_time_min"] = time_min
            if time_max is not None:
                state["latest_time_max"] = time_max
    return state


def _decode_int(value: bytes | None) -> int | None:
    if value is None:
        return None
    return int(value.decode("utf-8"))


def _decode_text(value: bytes | None) -> str | None:
    if value is None:
        return None
    return value.decode("utf-8")


def _parse_month_label(value: str | None) -> tuple[int, int] | None:
    if value is None:
        return None
    year, month = value.split("-", maxsplit=1)
    return int(year), int(month)


def _max_month_label(current: str | None, candidate: str | None) -> str | None:
    current_key = _parse_month_label(current)
    candidate_key = _parse_month_label(candidate)
    if current_key is None:
        return candidate
    if candidate_key is None:
        return current
    return candidate if candidate_key > current_key else current


def _iter_dataset_states(local_datasets: dict[str, Any]) -> list[dict[str, Any]]:
    states: list[dict[str, Any]] = []
    for dataset_name, dataset_state in local_datasets.items():
        intervals = dataset_state.get("intervals")
        if isinstance(intervals, dict):
            states.extend(
                interval_state
                for interval_state in intervals.values()
                if isinstance(interval_state, dict)
            )
        elif isinstance(dataset_state, dict):
            states.append(dataset_state)
    return states


def summarize_local_datasets(local_datasets: dict[str, Any]) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "has_local_data": False,
        "datasets_present": sorted(local_datasets),
        "latest_raw_month": None,
        "latest_extracted_month": None,
        "latest_parquet_month": None,
        "latest_data_timestamp": None,
        "latest_data_timestamp_field": None,
        "latest_data_dataset": None,
        "latest_data_interval": None,
    }
    states = _iter_dataset_states(local_datasets)
    for state in states:
        raw_count = int(state.get("raw_month_count", 0) or 0)
        extracted_count = int(state.get("extracted_month_count", 0) or 0)
        parquet_count = int(state.get("parquet_month_count", 0) or 0)
        if raw_count > 0 or extracted_count > 0 or parquet_count > 0:
            summary["has_local_data"] = True
        summary["latest_raw_month"] = _max_month_label(
            summary["latest_raw_month"], state.get("latest_raw_month")
        )
        summary["latest_extracted_month"] = _max_month_label(
            summary["latest_extracted_month"],
            state.get("latest_extracted_month"),
        )
        summary["latest_parquet_month"] = _max_month_label(
            summary["latest_parquet_month"],
            state.get("latest_parquet_month"),
        )

        timestamp_candidates = (
            ("latest_kline_close_time", state.get("latest_kline_close_time")),
            ("latest_kline_open_time", state.get("latest_kline_open_time")),
            (state.get("latest_time_column"), state.get("latest_time_max")),
        )
        for field_name, value in timestamp_candidates:
            if field_name is None or value is None:
                continue
            timestamp = int(value)
            current = summary["latest_data_timestamp"]
            if current is None or timestamp > current:
                summary["latest_data_timestamp"] = timestamp
                summary["latest_data_timestamp_field"] = (
                    field_name.replace("latest_", "")
                    if isinstance(field_name, str)
                    else str(field_name)
                )
                summary["latest_data_dataset"] = state.get("dataset")
                summary["latest_data_interval"] = state.get("interval")
    return summary


def scan_symbol_local_datasets(
    symbol: str,
    *,
    root: Path | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
) -> dict[str, Any]:
    base = symbol_root(symbol, exchange=exchange, market=market, root=root)
    if not base.exists():
        return {}

    datasets: dict[str, Any] = {}
    for dataset_dir in sorted(
        path
        for path in base.iterdir()
        if path.is_dir() and not path.name.startswith("_")
    ):
        dataset_name = dataset_dir.name
        interval_dirs = [
            path
            for path in dataset_dir.iterdir()
            if path.is_dir() and not path.name.startswith("_")
        ]
        if interval_dirs and all(
            (interval_dir / "raw").exists()
            or (interval_dir / "parquet").exists()
            or (interval_dir / "extracted").exists()
            for interval_dir in interval_dirs
        ):
            datasets[dataset_name] = {
                "intervals": {
                    interval_dir.name: _dataset_interval_state(
                        interval_dir, dataset=dataset_name, interval=interval_dir.name
                    )
                    for interval_dir in sorted(interval_dirs)
                }
            }
        else:
            datasets[dataset_name] = _dataset_interval_state(
                dataset_dir, dataset=dataset_name, interval=None
            )
    return datasets


def write_symbol_metadata_documents(
    *,
    exchange_info_document: dict[str, Any],
    universe_documents: dict[str, dict[str, Any]],
    root: Path | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
) -> dict[str, Path]:
    normalized_market = normalize_market(market)
    current_by_symbol = {
        item["symbol"]: item for item in exchange_info_document["symbols"]
    }
    universe_memberships: dict[str, list[str]] = {}
    archive_details: dict[str, dict[str, Any]] = {}

    for universe_name, document in universe_documents.items():
        for item in document["symbols"]:
            symbol = item["symbol"]
            universe_memberships.setdefault(symbol, []).append(universe_name)
            if "archive_path_prefix" in item:
                archive_details[symbol] = {
                    "archive_present": bool(item.get("archive_present", True)),
                    "archive_path_prefix": item.get("archive_path_prefix"),
                }

    written: dict[str, Path] = {}
    scope_document = universe_documents.get(SYMBOL_METADATA_SCOPE_UNIVERSE)
    if scope_document is not None:
        all_symbols = sorted(item["symbol"] for item in scope_document["symbols"])
    else:
        all_symbols = sorted(universe_memberships)
    for symbol in all_symbols:
        current = current_by_symbol.get(symbol)
        archive = archive_details.get(
            symbol, {"archive_present": False, "archive_path_prefix": None}
        )
        memberships = sorted(universe_memberships.get(symbol, []))
        payload = _empty_symbol_metadata(
            symbol, exchange=exchange, market=normalized_market
        )
        if current is not None:
            payload.update(
                {
                    "pair": current.get("pair"),
                    "baseAsset": current.get("baseAsset"),
                    "quoteAsset": current.get("quoteAsset"),
                    "marginAsset": current.get("marginAsset"),
                    "current_exchange_info_present": True,
                    "current_status": current.get("status"),
                    "contractType": current.get("contractType"),
                    "onboardDate": current.get("onboardDate"),
                    "deliveryDate": current.get("deliveryDate"),
                    "underlyingType": current.get("underlyingType"),
                    "underlyingSubType": current.get("underlyingSubType", []),
                    "pricePrecision": current.get("pricePrecision"),
                    "quantityPrecision": current.get("quantityPrecision"),
                    "filters": current.get("filters", []),
                    "orderTypes": current.get("orderTypes", []),
                    "timeInForce": current.get("timeInForce", []),
                }
            )
        local_datasets = scan_symbol_local_datasets(
            symbol,
            root=root,
            exchange=exchange,
            market=normalized_market,
        )
        payload.update(
            {
                "archive_present": archive["archive_present"],
                "archive_path_prefix": archive["archive_path_prefix"],
                "is_active": "active_universe" in memberships,
                "is_pending": "pending_universe" in memberships,
                "is_settling": "settling_universe" in memberships,
                "is_removed_or_delisted": "removed_or_delisted_universe" in memberships,
                "universe_memberships": memberships,
                "metadata_as_of_date": exchange_info_document["as_of_date"],
                "metadata_last_updated_at_utc": _now_utc(),
                "source_exchange_info_date": exchange_info_document["as_of_date"],
                "data_state_last_updated_at_utc": _now_utc(),
                "data_coverage": summarize_local_datasets(local_datasets),
                "local_datasets": local_datasets,
            }
        )
        path = symbol_metadata_path(
            symbol, exchange=exchange, market=normalized_market, root=root
        )
        snapshot_path = symbol_metadata_snapshot_path(
            symbol,
            exchange_info_document["as_of_date"],
            exchange=exchange,
            market=normalized_market,
            root=root,
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        snapshot_path.parent.mkdir(parents=True, exist_ok=True)
        snapshot_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        written[symbol] = path
    return written


def load_symbol_metadata(
    symbol: str,
    *,
    root: Path | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
) -> dict[str, Any]:
    path = symbol_metadata_path(symbol, exchange=exchange, market=market, root=root)
    return json.loads(path.read_text(encoding="utf-8"))


def refresh_symbol_data_state(
    symbol: str,
    *,
    root: Path | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
) -> dict[str, Any]:
    path = symbol_metadata_path(symbol, exchange=exchange, market=market, root=root)
    if path.exists():
        payload = json.loads(path.read_text(encoding="utf-8"))
    else:
        payload = _empty_symbol_metadata(symbol, exchange=exchange, market=market)

    payload["data_state_last_updated_at_utc"] = _now_utc()
    local_datasets = scan_symbol_local_datasets(
        symbol,
        root=root,
        exchange=exchange,
        market=market,
    )
    payload["data_coverage"] = summarize_local_datasets(local_datasets)
    payload["local_datasets"] = local_datasets
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
