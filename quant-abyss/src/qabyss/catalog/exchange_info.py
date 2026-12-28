from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from qabyss.config.settings import get_market_definition, normalize_market
from qabyss.sources.binance.rest import BinanceRestClient
from qabyss.utils.paths import exchange_info_normalized_path, exchange_info_raw_path


EXCHANGE_SYMBOL_FIELDS = (
    "symbol",
    "pair",
    "status",
    "contractType",
    "baseAsset",
    "quoteAsset",
    "marginAsset",
    "onboardDate",
    "deliveryDate",
    "underlyingType",
    "underlyingSubType",
    "pricePrecision",
    "quantityPrecision",
    "filters",
    "orderTypes",
    "timeInForce",
)


@dataclass(frozen=True)
class ExchangeInfoBuildResult:
    as_of_date: str
    market: str
    raw_path: Path
    normalized_path: Path
    symbol_count: int
    source_url: str


def utc_today_string() -> str:
    return dt.datetime.now(dt.timezone.utc).date().isoformat()


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_exchange_symbol(raw_symbol: dict[str, Any]) -> dict[str, Any]:
    normalized = {field: raw_symbol.get(field) for field in EXCHANGE_SYMBOL_FIELDS}
    normalized["underlyingSubType"] = list(raw_symbol.get("underlyingSubType", []))
    normalized["filters"] = list(raw_symbol.get("filters", []))
    normalized["orderTypes"] = list(raw_symbol.get("orderTypes", []))
    normalized["timeInForce"] = list(raw_symbol.get("timeInForce", []))
    return normalized


def normalize_exchange_info_document(
    payload: dict[str, Any],
    as_of_date: str,
    market: str = "usdm_futures",
    fetched_at_utc: str | None = None,
) -> dict[str, Any]:
    definition = get_market_definition(market)
    normalized_symbols = sorted(
        (normalize_exchange_symbol(symbol) for symbol in payload.get("symbols", [])),
        key=lambda symbol: symbol["symbol"],
    )
    return {
        "exchange": "binance",
        "market": definition.slug,
        "as_of_date": as_of_date,
        "source_url": definition.binance_exchange_info_url,
        "fetched_at_utc": fetched_at_utc or dt.datetime.now(dt.timezone.utc).isoformat(),
        "server_time": payload.get("serverTime"),
        "timezone": payload.get("timezone"),
        "futures_type": payload.get("futuresType"),
        "rate_limits": payload.get("rateLimits", []),
        "exchange_filters": payload.get("exchangeFilters", []),
        "symbol_count": len(normalized_symbols),
        "symbols": normalized_symbols,
    }


def build_exchange_info_snapshot(
    *,
    root: Path | None = None,
    market: str = "usdm_futures",
    as_of_date: str | None = None,
    client: BinanceRestClient | None = None,
    payload: dict[str, Any] | None = None,
) -> ExchangeInfoBuildResult:
    normalized_market = normalize_market(market)
    snapshot_date = as_of_date or utc_today_string()
    rest_client = client or BinanceRestClient()
    raw_payload = payload if payload is not None else rest_client.fetch_exchange_info(normalized_market)
    source_url = get_market_definition(normalized_market).binance_exchange_info_url

    raw_path = exchange_info_raw_path(snapshot_date, market=normalized_market, root=root)
    normalized_path = exchange_info_normalized_path(snapshot_date, market=normalized_market, root=root)

    write_json(raw_path, raw_payload)
    normalized_document = normalize_exchange_info_document(
        raw_payload,
        as_of_date=snapshot_date,
        market=normalized_market,
    )
    write_json(normalized_path, normalized_document)

    return ExchangeInfoBuildResult(
        as_of_date=snapshot_date,
        market=normalized_market,
        raw_path=raw_path,
        normalized_path=normalized_path,
        symbol_count=normalized_document["symbol_count"],
        source_url=source_url,
    )


def load_exchange_info_document_by_date(
    as_of_date: str,
    *,
    root: Path | None = None,
    market: str = "usdm_futures",
    exchange: str = "binance",
) -> dict[str, Any]:
    return read_json(exchange_info_normalized_path(as_of_date, exchange=exchange, market=market, root=root))


def latest_exchange_info_date(*, root: Path | None = None, market: str = "usdm_futures", exchange: str = "binance") -> str:
    directory = exchange_info_normalized_path("2000-01-01", exchange=exchange, market=market, root=root).parent
    if not directory.exists():
        raise FileNotFoundError(f"no normalized exchange info directory found at {directory}")
    candidates = sorted(path.name for path in directory.glob("exchange_symbols_*.json"))
    if not candidates:
        raise FileNotFoundError(f"no normalized exchange info files found in {directory}")
    latest_name = candidates[-1]
    return latest_name.removeprefix("exchange_symbols_").removesuffix(".json")


def load_latest_exchange_info_document(
    *,
    root: Path | None = None,
    market: str = "usdm_futures",
    exchange: str = "binance",
) -> dict[str, Any]:
    return load_exchange_info_document_by_date(
        latest_exchange_info_date(root=root, market=market, exchange=exchange),
        root=root,
        market=market,
        exchange=exchange,
    )


def load_latest_exchange_symbols(
    *,
    root: Path | None = None,
    market: str = "usdm_futures",
    exchange: str = "binance",
) -> list[dict[str, Any]]:
    return load_latest_exchange_info_document(root=root, market=market, exchange=exchange)["symbols"]
