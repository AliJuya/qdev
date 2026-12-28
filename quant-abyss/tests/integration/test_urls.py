from qabyss.sources.binance.urls import build_monthly_checksum_url, build_monthly_zip_url


def test_build_kline_url_uses_official_um_market_and_interval() -> None:
    url = build_monthly_zip_url("btcusdt", "klines", 2024, 1, interval="1m")
    assert url == "https://data.binance.vision/data/futures/um/monthly/klines/BTCUSDT/1m/BTCUSDT-1m-2024-01.zip"


def test_build_agg_trades_checksum_url_uses_official_filename() -> None:
    url = build_monthly_checksum_url("ctkusdt", "aggTrades", 2024, 1)
    assert url == (
        "https://data.binance.vision/data/futures/um/monthly/aggTrades/CTKUSDT/"
        "CTKUSDT-aggTrades-2024-01.zip.CHECKSUM"
    )
