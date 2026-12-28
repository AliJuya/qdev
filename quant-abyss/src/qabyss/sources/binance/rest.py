from __future__ import annotations

import json
import urllib.request

from qabyss.config.settings import get_market_definition, load_settings


class BinanceRestClient:
    def __init__(self, timeout_seconds: int | None = None) -> None:
        settings = load_settings()
        self.timeout_seconds = timeout_seconds or settings.request_timeout_seconds

    def fetch_json(self, url: str) -> dict[str, object]:
        with urllib.request.urlopen(url, timeout=self.timeout_seconds) as response:
            return json.load(response)

    def fetch_exchange_info(self, market: str = "usdm_futures") -> dict[str, object]:
        definition = get_market_definition(market)
        return self.fetch_json(definition.binance_exchange_info_url)
