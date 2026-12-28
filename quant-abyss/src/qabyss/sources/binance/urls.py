from __future__ import annotations

from qabyss.config.datasets import resolve_dataset
from qabyss.config.settings import BINANCE_VISION_BASE_URL, get_market_definition


def normalize_symbol(symbol: str) -> str:
    return symbol.strip().upper()


def resolve_vision_market(local_market: str) -> str:
    return get_market_definition(local_market).binance_vision_segment


def build_monthly_zip_url(
    symbol: str,
    dataset: str,
    year: int,
    month: int,
    interval: str | None = None,
    local_market: str = "usdm_futures",
) -> str:
    normalized_symbol = normalize_symbol(symbol)
    definition = resolve_dataset(dataset)
    vision_market = resolve_vision_market(local_market)
    filename = f"{definition.build_filename_stem(normalized_symbol, year, month, interval)}.zip"

    if definition.requires_interval:
        path = f"data/futures/{vision_market}/monthly/{definition.source_name}/{normalized_symbol}/{interval}/{filename}"
    else:
        path = f"data/futures/{vision_market}/monthly/{definition.source_name}/{normalized_symbol}/{filename}"
    return f"{BINANCE_VISION_BASE_URL}/{path}"


def build_monthly_checksum_url(
    symbol: str,
    dataset: str,
    year: int,
    month: int,
    interval: str | None = None,
    local_market: str = "usdm_futures",
) -> str:
    return f"{build_monthly_zip_url(symbol, dataset, year, month, interval, local_market)}.CHECKSUM"


def build_daily_zip_url(
    symbol: str,
    dataset: str,
    year: int,
    month: int,
    day: int,
    interval: str | None = None,
    local_market: str = "usdm_futures",
) -> str:
    normalized_symbol = normalize_symbol(symbol)
    definition = resolve_dataset(dataset)
    vision_market = resolve_vision_market(local_market)
    if definition.requires_interval:
        if interval is None:
            raise ValueError(f"dataset '{dataset}' requires an interval")
        filename = f"{normalized_symbol}-{interval}-{year:04d}-{month:02d}-{day:02d}.zip"
        path = f"data/futures/{vision_market}/daily/{definition.source_name}/{normalized_symbol}/{interval}/{filename}"
    else:
        filename = f"{normalized_symbol}-{definition.source_name}-{year:04d}-{month:02d}-{day:02d}.zip"
        path = f"data/futures/{vision_market}/daily/{definition.source_name}/{normalized_symbol}/{filename}"
    return f"{BINANCE_VISION_BASE_URL}/{path}"


def build_daily_checksum_url(
    symbol: str,
    dataset: str,
    year: int,
    month: int,
    day: int,
    interval: str | None = None,
    local_market: str = "usdm_futures",
) -> str:
    return f"{build_daily_zip_url(symbol, dataset, year, month, day, interval, local_market)}.CHECKSUM"
