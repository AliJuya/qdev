import sys

import pytest

import qabyss.__main__ as app


def test_download_monthly_accepts_universe(monkeypatch, tmp_path) -> None:
    captured: list[tuple[str, str, int, int, str | None, str]] = []

    class FakeDownloader:
        def __init__(self, data_root=None):
            self.data_root = data_root

        def download(self, request, extract=True):
            captured.append((request.symbol, request.dataset, request.year, request.month, request.interval, request.market))

            class Result:
                raw_zip_path = tmp_path / f"{request.symbol}.zip"

            return Result()

    monkeypatch.setattr(app, "BinanceRawMonthlyDownloader", FakeDownloader)
    monkeypatch.setattr(app, "load_universe_symbols", lambda *args, **kwargs: ["BTCUSDT", "ETHUSDT"])
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "qabyss",
            "download-monthly",
            "--universe",
            "downloader",
            "--dataset",
            "klines",
            "--interval",
            "1m",
            "--month",
            "2025-01",
            "--market",
            "usdm_futures",
            "--data-root",
            str(tmp_path),
        ],
    )

    assert app.main() == 0
    assert captured == [
        ("BTCUSDT", "klines", 2025, 1, "1m", "usdm_futures"),
        ("ETHUSDT", "klines", 2025, 1, "1m", "usdm_futures"),
    ]


def test_backfill_monthly_accepts_historical_universe(monkeypatch, tmp_path) -> None:
    captured = []

    class FakeRunner:
        def __init__(self, data_root=None):
            self.data_root = data_root

        def backfill_universe(self, **kwargs):
            captured.append(kwargs)

            class SymbolResult:
                symbol = "BTCUSDT"
                available_months = (1, 2)
                downloaded_count = 2
                reused_count = 0
                parquet_written_count = 2
                parquet_reused_count = 0

            class Result:
                symbol_results = (SymbolResult(),)

            return Result()

    monkeypatch.setattr(app, "HistoricalMonthlyBackfillRunner", FakeRunner)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "qabyss",
            "backfill-monthly",
            "--universe",
            "historical_download",
            "--dataset",
            "klines",
            "--interval",
            "1m",
            "--market",
            "usdm_futures",
            "--data-root",
            str(tmp_path),
        ],
    )

    assert app.main() == 0
    assert captured == [
        {
            "universe_name": "historical_download",
            "dataset": "klines",
            "interval": "1m",
            "market": "usdm_futures",
            "extract": True,
            "write_parquet": True,
            "start": None,
            "end": None,
            "cleanup": "none",
            "max_workers": 8,
            "progress": captured[0]["progress"],
            "stop_requested": captured[0]["stop_requested"],
        }
    ]
    assert callable(captured[0]["progress"])
    assert callable(captured[0]["stop_requested"])


def test_backfill_monthly_materialize_mode_accepts_historical_universe(monkeypatch, tmp_path) -> None:
    captured = []

    class FakeRunner:
        def __init__(self, data_root=None):
            self.data_root = data_root

        def materialize_universe(self, **kwargs):
            captured.append(kwargs)

            class SymbolResult:
                symbol = "BTCUSDT"
                available_months = (1,)
                downloaded_count = 0
                reused_count = 1
                skipped_download_count = 0
                parquet_written_count = 1
                parquet_reused_count = 0

            class Result:
                symbol_results = (SymbolResult(),)
                failed_symbol_count = 0

            return Result()

    monkeypatch.setattr(app, "HistoricalMonthlyBackfillRunner", FakeRunner)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "qabyss",
            "backfill-monthly",
            "--universe",
            "historical_download",
            "--dataset",
            "klines",
            "--interval",
            "1m",
            "--market",
            "usdm_futures",
            "--mode",
            "materialize",
            "--data-root",
            str(tmp_path),
        ],
    )

    assert app.main() == 0
    assert captured == [
        {
            "universe_name": "historical_download",
            "dataset": "klines",
            "interval": "1m",
            "market": "usdm_futures",
            "start": None,
            "end": None,
            "cleanup": "none",
            "progress": captured[0]["progress"],
            "max_workers": 8,
            "stop_requested": captured[0]["stop_requested"],
        }
    ]
    assert callable(captured[0]["progress"])
    assert callable(captured[0]["stop_requested"])


def test_backfill_monthly_download_mode_uses_download_worker_override(monkeypatch, tmp_path) -> None:
    captured = []

    class FakeRunner:
        def __init__(self, data_root=None):
            self.data_root = data_root

        def backfill_universe(self, **kwargs):
            captured.append(kwargs)

            class SymbolResult:
                symbol = "BTCUSDT"
                available_months = (1,)
                downloaded_count = 1
                reused_count = 0
                skipped_download_count = 0
                parquet_written_count = 0
                parquet_reused_count = 0

            class Result:
                symbol_results = (SymbolResult(),)
                failed_symbol_count = 0

            return Result()

    monkeypatch.setattr(app, "HistoricalMonthlyBackfillRunner", FakeRunner)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "qabyss",
            "backfill-monthly",
            "--universe",
            "historical_download",
            "--dataset",
            "klines",
            "--interval",
            "1m",
            "--market",
            "usdm_futures",
            "--mode",
            "download",
            "--workers",
            "8",
            "--download-workers",
            "24",
            "--data-root",
            str(tmp_path),
        ],
    )

    assert app.main() == 0
    assert captured[0]["max_workers"] == 24


def test_backfill_monthly_materialize_mode_uses_materialize_worker_override(monkeypatch, tmp_path) -> None:
    captured = []

    class FakeRunner:
        def __init__(self, data_root=None):
            self.data_root = data_root

        def materialize_universe(self, **kwargs):
            captured.append(kwargs)

            class SymbolResult:
                symbol = "BTCUSDT"
                available_months = (1,)
                downloaded_count = 0
                reused_count = 1
                skipped_download_count = 0
                parquet_written_count = 1
                parquet_reused_count = 0

            class Result:
                symbol_results = (SymbolResult(),)
                failed_symbol_count = 0

            return Result()

    monkeypatch.setattr(app, "HistoricalMonthlyBackfillRunner", FakeRunner)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "qabyss",
            "backfill-monthly",
            "--universe",
            "historical_download",
            "--dataset",
            "klines",
            "--interval",
            "1m",
            "--market",
            "usdm_futures",
            "--mode",
            "materialize",
            "--workers",
            "8",
            "--materialize-workers",
            "12",
            "--data-root",
            str(tmp_path),
        ],
    )

    assert app.main() == 0
    assert captured[0]["max_workers"] == 12


def test_backfill_monthly_agg_trades_allows_missing_interval_and_exclusions(monkeypatch, tmp_path) -> None:
    captured = []

    class FakeRunner:
        def __init__(self, data_root=None):
            self.data_root = data_root

        def backfill_universe(self, **kwargs):
            captured.append(kwargs)

            class SymbolResult:
                symbol = "ADAUSDT"
                available_months = (1,)
                downloaded_count = 1
                reused_count = 0
                skipped_download_count = 0
                parquet_written_count = 1
                parquet_reused_count = 0

            class Result:
                symbol_results = (SymbolResult(),)
                failed_symbol_count = 0

            return Result()

    monkeypatch.setattr(app, "HistoricalMonthlyBackfillRunner", FakeRunner)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "qabyss",
            "backfill-monthly",
            "--universe",
            "downloader",
            "--dataset",
            "aggTrades",
            "--market",
            "usdm_futures",
            "--exclude-symbol",
            "BTCUSDT",
            "--exclude-symbol",
            "ETHUSDT",
            "--data-root",
            str(tmp_path),
        ],
    )

    assert app.main() == 0
    assert captured[0]["interval"] is None
    assert captured[0]["excluded_symbols"] == ("BTCUSDT", "ETHUSDT")


def test_backfill_monthly_requires_interval_for_klines(monkeypatch, tmp_path) -> None:
    class FakeRunner:
        def __init__(self, data_root=None):
            self.data_root = data_root

    monkeypatch.setattr(app, "HistoricalMonthlyBackfillRunner", FakeRunner)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "qabyss",
            "backfill-monthly",
            "--universe",
            "historical_download",
            "--dataset",
            "klines",
            "--market",
            "usdm_futures",
            "--data-root",
            str(tmp_path),
        ],
    )

    with pytest.raises(SystemExit):
        app.main()
