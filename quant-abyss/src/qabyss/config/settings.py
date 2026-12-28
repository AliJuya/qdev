from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = PACKAGE_ROOT.parent.parent if PACKAGE_ROOT.parent.name == "src" else PACKAGE_ROOT.parent
WORKSPACE_ROOT = PROJECT_ROOT.parent


def _default_data_root() -> Path:
    workspace_candidate = WORKSPACE_ROOT / "data"
    if WORKSPACE_ROOT.name == "qdev":
        return workspace_candidate
    return PROJECT_ROOT / "data"


DEFAULT_DATA_ROOT = _default_data_root()
BINANCE_VISION_BASE_URL = "https://data.binance.vision"
BINANCE_FAPI_BASE_URL = "https://fapi.binance.com"


@dataclass(frozen=True)
class MarketDefinition:
    slug: str
    aliases: tuple[str, ...]
    binance_vision_segment: str
    binance_exchange_info_url: str


USDM_FUTURES = MarketDefinition(
    slug="usdm_futures",
    aliases=("usdm_futures", "usdt_m", "um"),
    binance_vision_segment="um",
    binance_exchange_info_url=f"{BINANCE_FAPI_BASE_URL}/fapi/v1/exchangeInfo",
)

MARKETS = {
    USDM_FUTURES.slug: USDM_FUTURES,
}

MARKET_ALIASES = {
    alias: definition.slug
    for definition in MARKETS.values()
    for alias in definition.aliases
}


@dataclass(frozen=True)
class StorageSettings:
    data_root: Path
    default_exchange: str = "binance"
    default_market: str = USDM_FUTURES.slug
    manifest_filename: str = "monthly_downloads.jsonl"
    download_chunk_size: int = 1024 * 1024
    request_timeout_seconds: int = 60


def load_settings(data_root: Path | None = None) -> StorageSettings:
    resolved_root = data_root or Path(os.getenv("QABYSS_DATA_ROOT", DEFAULT_DATA_ROOT))
    return StorageSettings(data_root=resolved_root)


def normalize_market(market: str | None) -> str:
    if market is None:
        return StorageSettings(data_root=DEFAULT_DATA_ROOT).default_market
    normalized = MARKET_ALIASES.get(market, market)
    if normalized not in MARKETS:
        supported = ", ".join(sorted(MARKETS))
        raise ValueError(f"unsupported market '{market}'. supported markets: {supported}")
    return normalized


def get_market_definition(market: str | None = None) -> MarketDefinition:
    return MARKETS[normalize_market(market)]
