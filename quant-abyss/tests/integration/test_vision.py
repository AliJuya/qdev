import urllib.error

from qabyss.sources.binance.vision import BinanceVisionClient, filter_archive_symbols


def test_filter_archive_symbols_keeps_usdt_and_rejects_delivery_suffixes() -> None:
    symbols = [
        "BTCUSDT",
        "1000PEPEUSDT",
        "1000BONKUSDT",
        "币安人生USDT",
        "我踏马来了USDT",
        "龙虾USDT",
        "ETHUSDC",
        "BTCUSDT_250627",
        "ETHUSDT_260626",
        "BTCUSDT",
    ]
    assert filter_archive_symbols(symbols) == ["1000BONKUSDT", "1000PEPEUSDT", "BTCUSDT"]


def test_binance_vision_client_retries_fetch_text(monkeypatch) -> None:
    attempts = {"count": 0}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            return b"ok"

    def fake_urlopen(url, timeout):
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise urllib.error.URLError("timeout")
        return FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    client = BinanceVisionClient(max_retries=2, retry_backoff_seconds=0)
    assert client.fetch_text("https://example.invalid/test.txt") == "ok"
    assert attempts["count"] == 3
