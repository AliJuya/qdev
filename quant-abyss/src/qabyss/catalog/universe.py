from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from qabyss.catalog.exchange_info import (
    load_exchange_info_document_by_date,
    load_latest_exchange_info_document,
    write_json,
)
from qabyss.catalog.symbol_status import write_symbol_metadata_documents
from qabyss.config.settings import normalize_market
from qabyss.sources.binance.vision import (
    BinanceVisionClient,
    build_vision_monthly_klines_prefix,
    filter_archive_symbols,
    is_valid_archive_symbol,
)
from qabyss.utils.paths import exchange_info_normalized_path, market_root, universe_file_path, universe_snapshot_path


UNIVERSE_NAME_ALIASES = {
    "active": "active_universe",
    "active_universe": "active_universe",
    "pending": "pending_universe",
    "pending_universe": "pending_universe",
    "settling": "settling_universe",
    "settling_universe": "settling_universe",
    "inactive": "inactive_current_universe",
    "inactive_current": "inactive_current_universe",
    "inactive_current_universe": "inactive_current_universe",
    "archive": "archive_universe",
    "archive_universe": "archive_universe",
    "historical_download": "historical_download_universe",
    "historical_download_universe": "historical_download_universe",
    "all_known": "historical_download_universe",
    "removed": "removed_or_delisted_universe",
    "removed_or_delisted": "removed_or_delisted_universe",
    "removed_or_delisted_universe": "removed_or_delisted_universe",
    "downloader": "downloader_universe",
    "downloader_universe": "downloader_universe",
}

CURRENT_UNIVERSE_ORDER = (
    "active_universe",
    "pending_universe",
    "settling_universe",
    "inactive_current_universe",
    "downloader_universe",
)
ARCHIVE_UNIVERSE_ORDER = (
    "archive_universe",
    "removed_or_delisted_universe",
    "historical_download_universe",
)
ALL_UNIVERSE_ORDER = CURRENT_UNIVERSE_ORDER + ARCHIVE_UNIVERSE_ORDER


@dataclass(frozen=True)
class UniverseBuildResult:
    as_of_date: str
    market: str
    source_exchange_info_date: str
    written_paths: dict[str, Path]


def resolve_universe_name(universe_name: str) -> str:
    try:
        return UNIVERSE_NAME_ALIASES[universe_name]
    except KeyError as exc:
        supported = ", ".join(sorted(UNIVERSE_NAME_ALIASES))
        raise ValueError(f"unsupported universe '{universe_name}'. supported aliases: {supported}") from exc


def list_symbol_folders(exchange: str = "binance", market: str = "usdm_futures", root: Path | None = None) -> list[str]:
    base = market_root(exchange=exchange, market=market, root=root)
    if not base.exists():
        return []
    return sorted(path.name for path in base.iterdir() if path.is_dir() and not path.name.startswith("_"))


def _sort_symbols(symbols: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(symbols, key=lambda symbol: symbol["symbol"])


def _build_universe_document(
    *,
    universe_name: str,
    symbols: list[dict[str, Any]],
    as_of_date: str,
    source_document: dict[str, Any],
    filter_rules: dict[str, Any],
    source_details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    sorted_symbols = _sort_symbols(symbols)
    return {
        "exchange": source_document["exchange"],
        "market": source_document["market"],
        "universe": universe_name,
        "as_of_date": as_of_date,
        "built_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "source_exchange_info_date": source_document["as_of_date"],
        "source_normalized_path": source_document.get("source_normalized_path"),
        "source_details": source_details or {},
        "filter_rules": filter_rules,
        "symbol_count": len(sorted_symbols),
        "symbols": sorted_symbols,
    }


def classify_current_universes(symbols: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    active = [symbol for symbol in symbols if symbol["status"] == "TRADING"]
    pending = [symbol for symbol in symbols if symbol["status"] == "PENDING_TRADING"]
    settling = [symbol for symbol in symbols if symbol["status"] == "SETTLING"]
    inactive_current = [symbol for symbol in symbols if symbol["status"] != "TRADING"]
    downloader = [
        symbol
        for symbol in symbols
        if symbol["status"] == "TRADING"
        and symbol["quoteAsset"] == "USDT"
        and symbol["contractType"] == "PERPETUAL"
        and is_valid_archive_symbol(symbol["symbol"])
    ]
    return {
        "active_universe": active,
        "pending_universe": pending,
        "settling_universe": settling,
        "inactive_current_universe": inactive_current,
        "downloader_universe": downloader,
    }


def _archive_symbol_record(symbol: str, market: str, current_symbol: dict[str, Any] | None = None) -> dict[str, Any]:
    definition = build_vision_monthly_klines_prefix(market)
    record: dict[str, Any] = {
        "symbol": symbol,
        "archive_path_prefix": f"{definition}{symbol}/",
        "current_exchange_info_present": current_symbol is not None,
    }
    if current_symbol is not None:
        record["current_status"] = current_symbol["status"]
        record["quoteAsset"] = current_symbol["quoteAsset"]
        record["contractType"] = current_symbol["contractType"]
    return record


def classify_archive_universes(
    archive_symbols: list[str],
    current_symbols: list[dict[str, Any]],
    *,
    market: str = "usdm_futures",
) -> dict[str, list[dict[str, Any]]]:
    current_by_symbol = {symbol["symbol"]: symbol for symbol in current_symbols}
    current_historical_candidates = {
        symbol["symbol"]
        for symbol in current_symbols
        if symbol["quoteAsset"] == "USDT"
        and is_valid_archive_symbol(symbol["symbol"])
    }
    archive_records = [
        _archive_symbol_record(symbol, market=market, current_symbol=current_by_symbol.get(symbol))
        for symbol in archive_symbols
    ]
    removed_records = [
        _archive_symbol_record(symbol, market=market, current_symbol=None)
        for symbol in archive_symbols
        if symbol not in current_by_symbol
    ]
    historical_download_records = [
        {
            **_archive_symbol_record(symbol, market=market, current_symbol=current_by_symbol.get(symbol)),
            "archive_present": symbol in archive_symbols,
        }
        for symbol in sorted(current_historical_candidates.union(archive_symbols))
    ]
    return {
        "archive_universe": archive_records,
        "removed_or_delisted_universe": removed_records,
        "historical_download_universe": historical_download_records,
    }


def universe_symbols(document: dict[str, Any]) -> list[str]:
    return [entry["symbol"] for entry in document["symbols"]]


def load_universe_symbols(
    universe_name: str,
    *,
    root: Path | None = None,
    market: str = "usdm_futures",
    exchange: str = "binance",
) -> list[str]:
    return universe_symbols(load_universe(universe_name, root=root, market=market, exchange=exchange))


def build_universe_snapshot(
    *,
    root: Path | None = None,
    market: str = "usdm_futures",
    as_of_date: str | None = None,
    exchange_info_date: str | None = None,
    source_document: dict[str, Any] | None = None,
    archive_symbols: list[str] | None = None,
    vision_client: BinanceVisionClient | None = None,
) -> UniverseBuildResult:
    normalized_market = normalize_market(market)
    snapshot_date = as_of_date or dt.datetime.now(dt.timezone.utc).date().isoformat()
    exchange_info_document = source_document if source_document is not None else (
        load_exchange_info_document_by_date(exchange_info_date, root=root, market=normalized_market)
        if exchange_info_date is not None
        else load_latest_exchange_info_document(root=root, market=normalized_market)
    )
    exchange_info_document = dict(exchange_info_document)
    exchange_info_document["source_normalized_path"] = str(
        exchange_info_normalized_path(exchange_info_document["as_of_date"], market=normalized_market, root=root)
    )
    current_classifications = classify_current_universes(exchange_info_document["symbols"])
    resolved_archive_symbols = (
        filter_archive_symbols(archive_symbols)
        if archive_symbols is not None
        else (vision_client or BinanceVisionClient()).discover_archive_klines_symbols(market=normalized_market)
    )
    archive_classifications = classify_archive_universes(
        resolved_archive_symbols,
        exchange_info_document["symbols"],
        market=normalized_market,
    )

    filter_rules = {
        "active_universe": {"status": ["TRADING"]},
        "pending_universe": {"status": ["PENDING_TRADING"]},
        "settling_universe": {"status": ["SETTLING"]},
        "inactive_current_universe": {"status_not": ["TRADING"]},
        "downloader_universe": {
            "status": ["TRADING"],
            "quoteAsset": ["USDT"],
            "contractType": ["PERPETUAL"],
        },
        "archive_universe": {
            "source": "binance_vision_monthly_klines",
            "symbol_pattern": "^[A-Z0-9]+USDT$",
            "ascii_only": True,
        },
        "removed_or_delisted_universe": {
            "source": "archive_universe - current_exchange_info_symbols",
        },
        "historical_download_universe": {
            "source": "archive_universe union current valid USDT symbols",
            "quoteAsset": ["USDT"],
            "symbol_pattern": "^[A-Z0-9]+USDT$",
            "ascii_only": True,
        },
    }
    archive_source_details = {
        "listing_prefix": build_vision_monthly_klines_prefix(normalized_market),
        "listing_bucket_url": "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision",
    }

    written_paths: dict[str, Path] = {}
    universe_documents: dict[str, dict[str, Any]] = {}
    for universe_name in CURRENT_UNIVERSE_ORDER:
        document = _build_universe_document(
            universe_name=universe_name,
            symbols=current_classifications[universe_name],
            as_of_date=snapshot_date,
            source_document=exchange_info_document,
            filter_rules=filter_rules[universe_name],
            source_details={
                "type": "current_exchange_info",
                "normalized_path": exchange_info_document["source_normalized_path"],
            },
        )
        path = universe_file_path(universe_name, market=normalized_market, root=root)
        write_json(path, document)
        written_paths[universe_name] = path
        universe_documents[universe_name] = document

    for universe_name in ARCHIVE_UNIVERSE_ORDER:
        document = _build_universe_document(
            universe_name=universe_name,
            symbols=archive_classifications[universe_name],
            as_of_date=snapshot_date,
            source_document=exchange_info_document,
            filter_rules=filter_rules[universe_name],
            source_details=archive_source_details,
        )
        path = universe_file_path(universe_name, market=normalized_market, root=root)
        write_json(path, document)
        written_paths[universe_name] = path
        universe_documents[universe_name] = document

    snapshot_document = {
        "exchange": exchange_info_document["exchange"],
        "market": exchange_info_document["market"],
        "as_of_date": snapshot_date,
        "built_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "source_exchange_info_date": exchange_info_document["as_of_date"],
        "universes": universe_documents,
    }
    snapshot_path = universe_snapshot_path(snapshot_date, market=normalized_market, root=root)
    write_json(snapshot_path, snapshot_document)
    written_paths["snapshot"] = snapshot_path
    symbol_metadata_paths = write_symbol_metadata_documents(
        exchange_info_document=exchange_info_document,
        universe_documents=universe_documents,
        root=root,
        exchange=exchange_info_document["exchange"],
        market=normalized_market,
    )
    if symbol_metadata_paths:
        written_paths["symbol_metadata_root"] = market_root(
            exchange=exchange_info_document["exchange"],
            market=normalized_market,
            root=root,
        )

    return UniverseBuildResult(
        as_of_date=snapshot_date,
        market=normalized_market,
        source_exchange_info_date=exchange_info_document["as_of_date"],
        written_paths=written_paths,
    )


def build_current_universe_snapshot(
    *,
    root: Path | None = None,
    market: str = "usdm_futures",
    as_of_date: str | None = None,
    exchange_info_date: str | None = None,
    source_document: dict[str, Any] | None = None,
    archive_symbols: list[str] | None = None,
    vision_client: BinanceVisionClient | None = None,
) -> UniverseBuildResult:
    return build_universe_snapshot(
        root=root,
        market=market,
        as_of_date=as_of_date,
        exchange_info_date=exchange_info_date,
        source_document=source_document,
        archive_symbols=archive_symbols,
        vision_client=vision_client,
    )


def load_universe(
    universe_name: str,
    *,
    root: Path | None = None,
    market: str = "usdm_futures",
    exchange: str = "binance",
) -> dict[str, Any]:
    path = universe_file_path(resolve_universe_name(universe_name), exchange=exchange, market=market, root=root)
    return json.loads(path.read_text(encoding="utf-8"))


def list_symbols(exchange: str = "binance", market: str = "usdm_futures", root: Path | None = None) -> list[str]:
    return list_symbol_folders(exchange=exchange, market=market, root=root)
