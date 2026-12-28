from qabyss.catalog.exchange_info import build_exchange_info_snapshot
from qabyss.catalog.symbol_status import load_symbol_metadata
from qabyss.catalog.universe import build_current_universe_snapshot, load_universe
from qabyss.utils.paths import symbol_metadata_path


def sample_exchange_info_payload() -> dict[str, object]:
    return {
        "timezone": "UTC",
        "serverTime": 1778176813969,
        "futuresType": "U_MARGINED",
        "rateLimits": [],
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
                "filters": [],
                "orderTypes": ["LIMIT"],
                "timeInForce": ["GTC"],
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
                "filters": [],
                "orderTypes": ["LIMIT"],
                "timeInForce": ["GTC"],
            },
            {
                "symbol": "BTCUSD_260626",
                "pair": "BTCUSD",
                "status": "TRADING",
                "contractType": "CURRENT_QUARTER",
                "baseAsset": "BTC",
                "quoteAsset": "BTC",
                "marginAsset": "BTC",
                "onboardDate": 1700000000002,
                "deliveryDate": 1780000000000,
                "underlyingType": "COIN",
                "underlyingSubType": ["POW"],
                "pricePrecision": 1,
                "quantityPrecision": 0,
                "filters": [],
                "orderTypes": ["LIMIT"],
                "timeInForce": ["GTC"],
            },
            {
                "symbol": "NEWUSDT",
                "pair": "NEWUSDT",
                "status": "PENDING_TRADING",
                "contractType": "PERPETUAL",
                "baseAsset": "NEW",
                "quoteAsset": "USDT",
                "marginAsset": "USDT",
                "onboardDate": 1700000000003,
                "deliveryDate": 4133404800000,
                "underlyingType": "COIN",
                "underlyingSubType": ["MEME"],
                "pricePrecision": 4,
                "quantityPrecision": 0,
                "filters": [],
                "orderTypes": ["LIMIT"],
                "timeInForce": ["GTC"],
            },
            {
                "symbol": "AMDUSDT",
                "pair": "AMDUSDT",
                "status": "TRADING",
                "contractType": "TRADIFI_PERPETUAL",
                "baseAsset": "AMD",
                "quoteAsset": "USDT",
                "marginAsset": "USDT",
                "onboardDate": 1700000000005,
                "deliveryDate": 4133404800000,
                "underlyingType": "EQUITY",
                "underlyingSubType": ["TradFi"],
                "pricePrecision": 2,
                "quantityPrecision": 0,
                "filters": [],
                "orderTypes": ["LIMIT"],
                "timeInForce": ["GTC"],
            },
            {
                "symbol": "OLDUSDT",
                "pair": "OLDUSDT",
                "status": "SETTLING",
                "contractType": "PERPETUAL",
                "baseAsset": "OLD",
                "quoteAsset": "USDT",
                "marginAsset": "USDT",
                "onboardDate": 1700000000004,
                "deliveryDate": 4133404800000,
                "underlyingType": "COIN",
                "underlyingSubType": ["MEME"],
                "pricePrecision": 4,
                "quantityPrecision": 0,
                "filters": [],
                "orderTypes": ["LIMIT"],
                "timeInForce": ["GTC"],
            },
            {
                "symbol": "币安人生USDT",
                "pair": "币安人生USDT",
                "status": "TRADING",
                "contractType": "PERPETUAL",
                "baseAsset": "币安人生",
                "quoteAsset": "USDT",
                "marginAsset": "USDT",
                "onboardDate": 1700000000006,
                "deliveryDate": 4133404800000,
                "underlyingType": "COIN",
                "underlyingSubType": ["MEME"],
                "pricePrecision": 4,
                "quantityPrecision": 0,
                "filters": [],
                "orderTypes": ["LIMIT"],
                "timeInForce": ["GTC"],
            },
        ],
    }


def test_build_current_universe_snapshot_creates_expected_categories(tmp_path) -> None:
    build_exchange_info_snapshot(
        root=tmp_path,
        as_of_date="2026-05-07",
        payload=sample_exchange_info_payload(),
    )
    result = build_current_universe_snapshot(
        root=tmp_path,
        as_of_date="2026-05-07",
        archive_symbols=[
            "BTCUSDT",
            "OLDUSDT",
            "1000PEPEUSDT",
            "BTCUSDT_250627",
            "ETHUSDC",
            "币安人生USDT",
        ],
    )
    assert "active_universe" in result.written_paths
    assert "archive_universe" in result.written_paths
    assert "snapshot" in result.written_paths

    active = load_universe("active", root=tmp_path)
    pending = load_universe("pending", root=tmp_path)
    settling = load_universe("settling", root=tmp_path)
    inactive = load_universe("inactive_current", root=tmp_path)
    downloader = load_universe("downloader", root=tmp_path)
    archive = load_universe("archive", root=tmp_path)
    historical = load_universe("historical_download", root=tmp_path)
    removed = load_universe("removed_or_delisted", root=tmp_path)
    btc_metadata = load_symbol_metadata("BTCUSDT", root=tmp_path)
    new_metadata = load_symbol_metadata("NEWUSDT", root=tmp_path)

    assert [item["symbol"] for item in active["symbols"]] == ["AMDUSDT", "BTCUSDT", "BTCUSD_260626", "ETHUSDC", "币安人生USDT"]
    assert [item["symbol"] for item in pending["symbols"]] == ["NEWUSDT"]
    assert [item["symbol"] for item in settling["symbols"]] == ["OLDUSDT"]
    assert [item["symbol"] for item in inactive["symbols"]] == ["NEWUSDT", "OLDUSDT"]
    assert [item["symbol"] for item in downloader["symbols"]] == ["BTCUSDT"]
    assert [item["symbol"] for item in archive["symbols"]] == ["1000PEPEUSDT", "BTCUSDT", "OLDUSDT"]
    assert [item["symbol"] for item in historical["symbols"]] == ["1000PEPEUSDT", "AMDUSDT", "BTCUSDT", "NEWUSDT", "OLDUSDT"]
    assert [item["symbol"] for item in removed["symbols"]] == ["1000PEPEUSDT"]
    assert downloader["filter_rules"] == {
        "status": ["TRADING"],
        "quoteAsset": ["USDT"],
        "contractType": ["PERPETUAL"],
    }
    assert historical["symbols"][3]["archive_present"] is False
    assert archive["source_details"]["listing_prefix"] == "data/futures/um/monthly/klines/"
    assert btc_metadata["current_status"] == "TRADING"
    assert btc_metadata["is_active"] is True
    assert btc_metadata["archive_present"] is True
    assert "historical_download_universe" in btc_metadata["universe_memberships"]
    assert symbol_metadata_path("AMDUSDT", root=tmp_path).exists() is True
    assert btc_metadata["data_coverage"]["has_local_data"] is False
    assert new_metadata["is_pending"] is True
    assert new_metadata["archive_present"] is False
    assert new_metadata["data_coverage"]["latest_data_timestamp"] is None
    assert symbol_metadata_path("ETHUSDC", root=tmp_path).exists() is False
    assert symbol_metadata_path("BTCUSD_260626", root=tmp_path).exists() is False
