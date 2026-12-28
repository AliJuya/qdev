from qabyss.catalog.exchange_info import (
    build_exchange_info_snapshot,
    latest_exchange_info_date,
    load_latest_exchange_symbols,
)


def sample_exchange_info_payload() -> dict[str, object]:
    return {
        "timezone": "UTC",
        "serverTime": 1778176813969,
        "futuresType": "U_MARGINED",
        "rateLimits": [{"rateLimitType": "REQUEST_WEIGHT", "interval": "MINUTE", "limit": 2400}],
        "exchangeFilters": [],
        "symbols": [
            {
                "symbol": "BTCUSDT",
                "pair": "BTCUSDT",
                "status": "TRADING",
                "contractType": "PERPETUAL",
                "baseAsset": "BTC",
                "quoteAsset": "USDT",
                "marginAsset": "USDT",
                "onboardDate": 1700000000000,
                "deliveryDate": 4133404800000,
                "underlyingType": "COIN",
                "underlyingSubType": ["POW"],
                "pricePrecision": 2,
                "quantityPrecision": 3,
                "filters": [{"filterType": "PRICE_FILTER", "tickSize": "0.10"}],
                "orderTypes": ["LIMIT", "MARKET"],
                "timeInForce": ["GTC", "IOC"],
            },
            {
                "symbol": "ETHUSDC",
                "pair": "ETHUSDC",
                "status": "TRADING",
                "contractType": "PERPETUAL",
                "baseAsset": "ETH",
                "quoteAsset": "USDC",
                "marginAsset": "USDC",
                "onboardDate": 1700000000001,
                "deliveryDate": 4133404800000,
                "underlyingType": "COIN",
                "underlyingSubType": ["L1"],
                "pricePrecision": 2,
                "quantityPrecision": 3,
                "filters": [{"filterType": "LOT_SIZE", "stepSize": "0.001"}],
                "orderTypes": ["LIMIT", "MARKET"],
                "timeInForce": ["GTC"],
            },
        ],
    }


def test_build_exchange_info_snapshot_writes_raw_and_normalized_files(tmp_path) -> None:
    result = build_exchange_info_snapshot(
        root=tmp_path,
        as_of_date="2026-05-07",
        payload=sample_exchange_info_payload(),
    )
    assert result.raw_path.exists()
    assert result.normalized_path.exists()
    assert result.symbol_count == 2
    assert latest_exchange_info_date(root=tmp_path) == "2026-05-07"
    symbols = load_latest_exchange_symbols(root=tmp_path)
    assert symbols[0]["symbol"] == "BTCUSDT"
    assert symbols[0]["filters"][0]["filterType"] == "PRICE_FILTER"
