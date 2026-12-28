from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from qabyss.ingest.updater import HistoricalMonthlyBackfillRunner
from qabyss.utils.time import YearMonth


class FakeVisionClient:
    def discover_available_monthly_archives(self, *, symbol, dataset, interval=None, market="usdm_futures"):
        assert dataset == "klines"
        assert interval == "1m"
        mapping = {
            "BTCUSDT": [YearMonth(2024, 1), YearMonth(2024, 2), YearMonth(2024, 3)],
            "NEWUSDT": [],
        }
        return mapping[symbol]


class FakeDownloader:
    def __init__(self, data_root: Path):
        self.settings = type("Settings", (), {"data_root": data_root})()
        self.requests = []

    def download(self, request, extract=False):
        self.requests.append((request.symbol, request.dataset, request.year, request.month, request.interval, extract))
        return type(
            "Result",
            (),
            {
                "reused_existing_file": False,
                "extracted_csv_path": None,
                "request": request,
            },
        )()


def test_backfill_runner_downloads_filtered_months_for_universe(tmp_path: Path) -> None:
    universe_dir = tmp_path / "binance" / "usdm_futures" / "_universe"
    universe_dir.mkdir(parents=True, exist_ok=True)
    universe_dir.joinpath("historical_download_universe.json").write_text(
        '{"symbols":[{"symbol":"BTCUSDT"},{"symbol":"NEWUSDT"}]}',
        encoding="utf-8",
    )

    downloader = FakeDownloader(tmp_path)
    runner = HistoricalMonthlyBackfillRunner(
        data_root=tmp_path,
        vision_client=FakeVisionClient(),
        downloader=downloader,
    )
    result = runner.backfill_universe(
        universe_name="historical_download",
        dataset="klines",
        interval="1m",
        start=YearMonth(2024, 2),
        end=YearMonth(2024, 3),
    )

    assert result.symbol_count == 2
    assert result.archive_count == 2
    assert downloader.requests == [
        ("BTCUSDT", "klines", 2024, 2, "1m", False),
        ("BTCUSDT", "klines", 2024, 3, "1m", False),
    ]


def test_backfill_runner_excludes_requested_symbols_from_universe(tmp_path: Path) -> None:
    universe_dir = tmp_path / "binance" / "usdm_futures" / "_universe"
    universe_dir.mkdir(parents=True, exist_ok=True)
    universe_dir.joinpath("downloader_universe.json").write_text(
        '{"symbols":[{"symbol":"BTCUSDT"},{"symbol":"ETHUSDT"},{"symbol":"ADAUSDT"}]}',
        encoding="utf-8",
    )

    class AggTradeVisionClient:
        def discover_available_monthly_archives(self, *, symbol, dataset, interval=None, market="usdm_futures"):
            assert dataset == "aggTrades"
            assert interval is None
            return [YearMonth(2026, 1)]

    downloader = FakeDownloader(tmp_path)
    runner = HistoricalMonthlyBackfillRunner(
        data_root=tmp_path,
        vision_client=AggTradeVisionClient(),
        downloader=downloader,
    )
    result = runner.backfill_universe(
        universe_name="downloader",
        dataset="aggTrades",
        interval=None,
        excluded_symbols=("BTCUSDT", "ETHUSDT"),
    )

    assert result.symbol_count == 1
    assert result.symbol_results[0].symbol == "ADAUSDT"
    assert downloader.requests == [
        ("ADAUSDT", "aggTrades", 2026, 1, None, False),
    ]


class FakeParquetWriter:
    def __init__(self):
        self.downloads = []

    def inspect_existing_month(self, request):
        return None

    def write_download(self, download, *, overwrite=False):
        self.downloads.append(download.request.symbol)

        class Result:
            reused_existing_file = False

        return Result()


def test_backfill_runner_writes_parquet_when_enabled(tmp_path: Path) -> None:
    universe_dir = tmp_path / "binance" / "usdm_futures" / "_universe"
    universe_dir.mkdir(parents=True, exist_ok=True)
    universe_dir.joinpath("historical_download_universe.json").write_text(
        '{"symbols":[{"symbol":"BTCUSDT"}]}',
        encoding="utf-8",
    )

    class DownloadWithCsv(FakeDownloader):
        def download(self, request, extract=False):
            self.requests.append((request.symbol, request.dataset, request.year, request.month, request.interval, extract))
            csv_path = tmp_path / f"{request.symbol}-{request.year:04d}-{request.month:02d}.csv"
            csv_path.write_text("header\n", encoding="utf-8")
            return type(
                "Result",
                (),
                {
                    "reused_existing_file": False,
                    "extracted_csv_path": csv_path,
                    "request": request,
                },
            )()

    downloader = DownloadWithCsv(tmp_path)
    writer = FakeParquetWriter()
    runner = HistoricalMonthlyBackfillRunner(
        data_root=tmp_path,
        vision_client=FakeVisionClient(),
        downloader=downloader,
        writer=writer,
    )
    result = runner.backfill_universe(
        universe_name="historical_download",
        dataset="klines",
        interval="1m",
        extract=True,
        write_parquet=True,
        start=YearMonth(2024, 1),
        end=YearMonth(2024, 1),
    )

    assert result.symbol_results[0].parquet_written_count == 1
    assert writer.downloads == ["BTCUSDT"]


def test_backfill_runner_skips_download_when_parquet_exists(tmp_path: Path) -> None:
    class ExistingParquetWriter:
        def inspect_existing_month(self, request):
            return type(
                "Written",
                (),
                {
                    "request": request,
                    "parquet_path": tmp_path / f"{request.symbol}-{request.year:04d}-{request.month:02d}.parquet",
                    "row_count": 123,
                    "compression": "zstd",
                    "reused_existing_file": True,
                },
            )()

        def write_download(self, download, *, overwrite=False):
            raise AssertionError("write_download should not be called when parquet already exists")

    downloader = FakeDownloader(tmp_path)
    runner = HistoricalMonthlyBackfillRunner(
        data_root=tmp_path,
        vision_client=FakeVisionClient(),
        downloader=downloader,
        writer=ExistingParquetWriter(),
    )

    result = runner.backfill_symbol(
        symbol="BTCUSDT",
        dataset="klines",
        interval="1m",
        extract=True,
        write_parquet=True,
        start=YearMonth(2024, 2),
        end=YearMonth(2024, 2),
    )

    assert result.skipped_download_count == 1
    assert downloader.requests == []
    assert result.parquet_reused_count == 1


def test_backfill_runner_cleanup_prunes_raw_and_extracted_after_existing_parquet(tmp_path: Path) -> None:
    class ExistingParquetWriter:
        def inspect_existing_month(self, request):
            parquet_path = tmp_path / "binance" / "usdm_futures" / request.symbol / "klines" / "1m" / "parquet" / "2024" / "01.parquet"
            parquet_path.parent.mkdir(parents=True, exist_ok=True)
            pq.write_table(pa.table({"open_time": [1]}), parquet_path)
            return type(
                "Written",
                (),
                {
                    "request": request,
                    "parquet_path": parquet_path,
                    "row_count": 123,
                    "compression": "zstd",
                    "reused_existing_file": True,
                },
            )()

        def write_download(self, download, *, overwrite=False):
            raise AssertionError("write_download should not be called when parquet already exists")

    raw_dir = tmp_path / "binance" / "usdm_futures" / "BTCUSDT" / "klines" / "1m" / "raw"
    extracted_dir = tmp_path / "binance" / "usdm_futures" / "BTCUSDT" / "klines" / "1m" / "extracted"
    raw_dir.mkdir(parents=True, exist_ok=True)
    extracted_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.joinpath("BTCUSDT-1m-2024-01.zip").write_bytes(b"zip")
    extracted_dir.joinpath("BTCUSDT-1m-2024-01.csv").write_text("data\n", encoding="utf-8")

    runner = HistoricalMonthlyBackfillRunner(
        data_root=tmp_path,
        vision_client=FakeVisionClient(),
        downloader=FakeDownloader(tmp_path),
        writer=ExistingParquetWriter(),
    )

    runner.backfill_symbol(
        symbol="BTCUSDT",
        dataset="klines",
        interval="1m",
        extract=True,
        write_parquet=True,
        start=YearMonth(2024, 1),
        end=YearMonth(2024, 1),
        cleanup="raw_and_extracted",
    )

    assert raw_dir.exists()
    assert extracted_dir.exists()
    assert list(raw_dir.glob("*.zip")) == []
    assert list(extracted_dir.glob("*.csv")) == []


def test_backfill_runner_emits_progress_events(tmp_path: Path) -> None:
    events = []
    downloader = FakeDownloader(tmp_path)
    runner = HistoricalMonthlyBackfillRunner(
        data_root=tmp_path,
        vision_client=FakeVisionClient(),
        downloader=downloader,
    )

    result = runner.backfill_symbol(
        symbol="BTCUSDT",
        dataset="klines",
        interval="1m",
        start=YearMonth(2024, 2),
        end=YearMonth(2024, 2),
        progress=lambda event, payload: events.append((event, payload)),
    )

    assert result.downloaded_count == 1
    assert [event for event, _ in events] == ["symbol_start", "month_complete", "symbol_complete"]
    assert events[0][1]["month_count"] == 1
    assert events[1][1]["month"] == "2024-02"
    assert events[1][1]["raw_action"] == "downloaded"
    assert events[2][1]["downloaded_count"] == 1


def test_backfill_runner_stops_before_next_symbol_when_requested(tmp_path: Path) -> None:
    universe_dir = tmp_path / "binance" / "usdm_futures" / "_universe"
    universe_dir.mkdir(parents=True, exist_ok=True)
    universe_dir.joinpath("historical_download_universe.json").write_text(
        '{"symbols":[{"symbol":"BTCUSDT"},{"symbol":"NEWUSDT"}]}',
        encoding="utf-8",
    )

    downloader = FakeDownloader(tmp_path)
    runner = HistoricalMonthlyBackfillRunner(
        data_root=tmp_path,
        vision_client=FakeVisionClient(),
        downloader=downloader,
    )
    stop_state = {"requested": False}

    def progress(event, payload):
        if event == "symbol_complete":
            stop_state["requested"] = True

    result = runner.backfill_universe(
        universe_name="historical_download",
        dataset="klines",
        interval="1m",
        start=YearMonth(2024, 1),
        end=YearMonth(2024, 1),
        progress=progress,
        stop_requested=lambda: stop_state["requested"],
    )

    assert result.symbol_count == 1
    assert [item[0] for item in downloader.requests] == ["BTCUSDT"]


def test_backfill_runner_continues_after_symbol_failure(tmp_path: Path) -> None:
    universe_dir = tmp_path / "binance" / "usdm_futures" / "_universe"
    universe_dir.mkdir(parents=True, exist_ok=True)
    universe_dir.joinpath("historical_download_universe.json").write_text(
        '{"symbols":[{"symbol":"BTCUSDT"},{"symbol":"FAILUSDT"}]}',
        encoding="utf-8",
    )

    class FailureVisionClient(FakeVisionClient):
        def discover_available_monthly_archives(self, *, symbol, dataset, interval=None, market="usdm_futures"):
            if symbol == "FAILUSDT":
                return [YearMonth(2024, 1)]
            return super().discover_available_monthly_archives(
                symbol=symbol,
                dataset=dataset,
                interval=interval,
                market=market,
            )

    class FailureDownloader(FakeDownloader):
        def download(self, request, extract=False):
            if request.symbol == "FAILUSDT":
                raise TimeoutError("network timeout")
            return super().download(request, extract=extract)

    events = []
    runner = HistoricalMonthlyBackfillRunner(
        data_root=tmp_path,
        vision_client=FailureVisionClient(),
        downloader=FailureDownloader(tmp_path),
    )
    result = runner.backfill_universe(
        universe_name="historical_download",
        dataset="klines",
        interval="1m",
        start=YearMonth(2024, 1),
        end=YearMonth(2024, 1),
        progress=lambda event, payload: events.append((event, payload)),
    )

    assert result.symbol_count == 2
    assert result.failed_symbol_count == 1
    assert result.symbol_results[0].successful is True
    assert result.symbol_results[1].successful is False
    assert result.symbol_results[1].failed_month == "2024-01"
    assert "TimeoutError" in (result.symbol_results[1].error_message or "")
    assert any(event == "symbol_failed" and payload["symbol"] == "FAILUSDT" for event, payload in events)


def test_materialize_symbol_uses_local_raw_archives(tmp_path: Path) -> None:
    raw_dir = tmp_path / "binance" / "usdm_futures" / "BTCUSDT" / "klines" / "1m" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.joinpath("BTCUSDT-1m-2024-01.zip").write_bytes(b"zip")

    class LocalDownloader(FakeDownloader):
        def extract_local_csv(self, request):
            csv_path = tmp_path / f"{request.symbol}-{request.year:04d}-{request.month:02d}.csv"
            csv_path.write_text("1577836800000,1,1,1,1,1,1577836859999,1,1,1,1,0\n", encoding="utf-8")
            return csv_path

    class LocalWriter:
        def inspect_existing_month(self, request):
            return None

        def write_month_from_csv(self, request, csv_path, *, overwrite=False):
            return type(
                "Written",
                (),
                {
                    "request": request,
                    "parquet_path": tmp_path / f"{request.symbol}-{request.year:04d}-{request.month:02d}.parquet",
                    "row_count": 1,
                    "compression": "zstd",
                    "reused_existing_file": False,
                },
            )()

    runner = HistoricalMonthlyBackfillRunner(
        data_root=tmp_path,
        vision_client=FakeVisionClient(),
        downloader=LocalDownloader(tmp_path),
        writer=LocalWriter(),
    )

    result = runner.materialize_symbol(
        symbol="BTCUSDT",
        dataset="klines",
        interval="1m",
    )

    assert [month.to_key() for month in result.available_months] == ["2024-01"]
    assert result.downloaded_count == 0
    assert result.reused_count == 1
    assert result.parquet_written_count == 1
