from __future__ import annotations

import datetime as dt
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path

from qabyss.catalog.manifest import MonthlyArchiveManifestEntry, append_manifest_entry
from qabyss.catalog.symbol_status import refresh_symbol_data_state
from qabyss.config.datasets import resolve_dataset
from qabyss.config.settings import load_settings, normalize_market
from qabyss.sources.binance.urls import (
    build_daily_checksum_url,
    build_daily_zip_url,
    build_monthly_checksum_url,
    build_monthly_zip_url,
)
from qabyss.sources.binance.vision import BinanceVisionClient
from qabyss.utils.hashing import parse_binance_checksum
from qabyss.utils.paths import (
    checksum_path,
    daily_checksum_path,
    daily_extracted_csv_path,
    daily_raw_archive_path,
    extracted_csv_path,
    manifest_path,
    raw_archive_path,
)
from qabyss.utils.time import YearMonth
from qabyss.validation.checksums import verify_sha256


@dataclass(frozen=True)
class MonthlyDownloadRequest:
    symbol: str
    dataset: str
    year: int
    month: int
    interval: str | None = None
    exchange: str = "binance"
    market: str = "usdm_futures"

    def __post_init__(self) -> None:
        object.__setattr__(self, "symbol", self.symbol.upper())
        object.__setattr__(self, "market", normalize_market(self.market))
        resolve_dataset(self.dataset)
        YearMonth(self.year, self.month)

    @classmethod
    def from_string(cls, symbol: str, dataset: str, year_month: str, interval: str | None = None) -> "MonthlyDownloadRequest":
        parsed = YearMonth.from_string(year_month)
        return cls(symbol=symbol, dataset=dataset, year=parsed.year, month=parsed.month, interval=interval)


@dataclass(frozen=True)
class DailyDownloadRequest:
    symbol: str
    dataset: str
    year: int
    month: int
    day: int
    interval: str | None = None
    exchange: str = "binance"
    market: str = "usdm_futures"

    def __post_init__(self) -> None:
        object.__setattr__(self, "symbol", self.symbol.upper())
        object.__setattr__(self, "market", normalize_market(self.market))
        resolve_dataset(self.dataset)
        dt.date(self.year, self.month, self.day)

    @classmethod
    def from_string(cls, symbol: str, dataset: str, day: str, interval: str | None = None) -> "DailyDownloadRequest":
        parsed = dt.date.fromisoformat(day)
        return cls(symbol=symbol, dataset=dataset, year=parsed.year, month=parsed.month, day=parsed.day, interval=interval)

    @property
    def day_date(self) -> dt.date:
        return dt.date(self.year, self.month, self.day)


@dataclass(frozen=True)
class DownloadedMonthlyArchive:
    request: MonthlyDownloadRequest
    source_url: str
    checksum_url: str
    raw_zip_path: Path
    checksum_path: Path
    extracted_csv_path: Path | None
    expected_sha256: str
    actual_sha256: str
    size_bytes: int
    last_modified: str | None
    reused_existing_file: bool


@dataclass(frozen=True)
class DownloadedDailyArchive:
    request: DailyDownloadRequest
    source_url: str
    checksum_url: str
    raw_zip_path: Path
    checksum_path: Path
    extracted_csv_path: Path | None
    expected_sha256: str
    actual_sha256: str
    size_bytes: int
    last_modified: str | None
    reused_existing_file: bool


class BinanceRawMonthlyDownloader:
    def __init__(self, data_root: Path | None = None, client: BinanceVisionClient | None = None) -> None:
        self.settings = load_settings(data_root)
        self.client = client or BinanceVisionClient()

    def download(self, request: MonthlyDownloadRequest, extract: bool = True) -> DownloadedMonthlyArchive:
        definition = resolve_dataset(request.dataset)
        source_url = build_monthly_zip_url(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            interval=request.interval,
            local_market=request.market,
        )
        checksum_url = build_monthly_checksum_url(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            interval=request.interval,
            local_market=request.market,
        )

        checksum_text = self.client.fetch_text(checksum_url)
        expected_sha256, expected_filename = parse_binance_checksum(checksum_text)
        raw_path = raw_archive_path(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            interval=request.interval,
            exchange=request.exchange,
            market=request.market,
            root=self.settings.data_root,
        )
        checksum_file_path = checksum_path(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            interval=request.interval,
            exchange=request.exchange,
            market=request.market,
            root=self.settings.data_root,
        )

        reused_existing_file = False
        last_modified = None
        size_bytes = raw_path.stat().st_size if raw_path.exists() else 0

        should_write_manifest = True
        if raw_path.exists() and checksum_file_path.exists():
            checksum_text = checksum_file_path.read_text(encoding="utf-8")
            expected_sha256, expected_filename = parse_binance_checksum(checksum_text)
            if raw_path.name != expected_filename:
                raise ValueError(f"filename mismatch: expected {expected_filename}, computed {raw_path.name}")
            actual_sha256 = verify_sha256(raw_path, expected_sha256)
            reused_existing_file = True
            should_write_manifest = False
        else:
            checksum_text = self.client.fetch_text(checksum_url)
            expected_sha256, expected_filename = parse_binance_checksum(checksum_text)

            if raw_path.name != expected_filename:
                raise ValueError(f"filename mismatch: expected {expected_filename}, computed {raw_path.name}")

            checksum_file_path.parent.mkdir(parents=True, exist_ok=True)
            checksum_file_path.write_text(checksum_text, encoding="utf-8", newline="\n")

            if raw_path.exists():
                actual_sha256 = verify_sha256(raw_path, expected_sha256)
                reused_existing_file = True
                should_write_manifest = False
            else:
                remote = self.client.download_file(source_url, raw_path)
                actual_sha256 = verify_sha256(raw_path, expected_sha256)
                size_bytes = remote.content_length or raw_path.stat().st_size
                last_modified = remote.last_modified

        extracted_path: Path | None = None
        if extract:
            extracted_path = self._extract_csv(
                raw_path,
                symbol=request.symbol,
                dataset=definition.slug,
                year=request.year,
                month=request.month,
                interval=request.interval,
                exchange=request.exchange,
                market=request.market,
            )

        if size_bytes == 0:
            size_bytes = raw_path.stat().st_size

        if should_write_manifest:
            entry = MonthlyArchiveManifestEntry(
                exchange=request.exchange,
                market=request.market,
                symbol=request.symbol,
                dataset=definition.slug,
                source_dataset=definition.source_name,
                interval=request.interval,
                year=request.year,
                month=request.month,
                source_url=source_url,
                checksum_url=checksum_url,
                raw_zip_path=str(raw_path),
                checksum_path=str(checksum_file_path),
                extracted_csv_path=str(extracted_path) if extracted_path is not None else None,
                expected_sha256=expected_sha256,
                actual_sha256=actual_sha256,
                size_bytes=size_bytes,
                downloaded_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                last_modified=last_modified,
                checksum_verified=True,
            )
            append_manifest_entry(
                manifest_path(exchange=request.exchange, market=request.market, root=self.settings.data_root),
                entry,
            )

        refresh_symbol_data_state(
            request.symbol,
            root=self.settings.data_root,
            exchange=request.exchange,
            market=request.market,
        )

        return DownloadedMonthlyArchive(
            request=request,
            source_url=source_url,
            checksum_url=checksum_url,
            raw_zip_path=raw_path,
            checksum_path=checksum_file_path,
            extracted_csv_path=extracted_path,
            expected_sha256=expected_sha256,
            actual_sha256=actual_sha256,
            size_bytes=size_bytes,
            last_modified=last_modified,
            reused_existing_file=reused_existing_file,
        )

    def download_daily(self, request: DailyDownloadRequest, extract: bool = True) -> DownloadedDailyArchive:
        definition = resolve_dataset(request.dataset)
        source_url = build_daily_zip_url(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            day=request.day,
            interval=request.interval,
            local_market=request.market,
        )
        checksum_url = build_daily_checksum_url(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            day=request.day,
            interval=request.interval,
            local_market=request.market,
        )
        raw_path = daily_raw_archive_path(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            day=request.day,
            interval=request.interval,
            exchange=request.exchange,
            market=request.market,
            root=self.settings.data_root,
        )
        checksum_file_path = daily_checksum_path(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            day=request.day,
            interval=request.interval,
            exchange=request.exchange,
            market=request.market,
            root=self.settings.data_root,
        )

        reused_existing_file = False
        last_modified = None
        size_bytes = raw_path.stat().st_size if raw_path.exists() else 0

        if raw_path.exists() and checksum_file_path.exists():
            checksum_text = checksum_file_path.read_text(encoding="utf-8")
            expected_sha256, expected_filename = parse_binance_checksum(checksum_text)
            if raw_path.name != expected_filename:
                raise ValueError(f"filename mismatch: expected {expected_filename}, computed {raw_path.name}")
            actual_sha256 = verify_sha256(raw_path, expected_sha256)
            reused_existing_file = True
        else:
            checksum_text = self.client.fetch_text(checksum_url)
            expected_sha256, expected_filename = parse_binance_checksum(checksum_text)
            if raw_path.name != expected_filename:
                raise ValueError(f"filename mismatch: expected {expected_filename}, computed {raw_path.name}")

            checksum_file_path.parent.mkdir(parents=True, exist_ok=True)
            checksum_file_path.write_text(checksum_text, encoding="utf-8", newline="\n")
            if raw_path.exists():
                actual_sha256 = verify_sha256(raw_path, expected_sha256)
                reused_existing_file = True
            else:
                remote = self.client.download_file(source_url, raw_path)
                actual_sha256 = verify_sha256(raw_path, expected_sha256)
                size_bytes = remote.content_length or raw_path.stat().st_size
                last_modified = remote.last_modified

        extracted_path: Path | None = None
        if extract:
            extracted_path = self._extract_daily_csv(
                raw_path,
                symbol=request.symbol,
                dataset=definition.slug,
                year=request.year,
                month=request.month,
                day=request.day,
                interval=request.interval,
                exchange=request.exchange,
                market=request.market,
            )

        refresh_symbol_data_state(
            request.symbol,
            root=self.settings.data_root,
            exchange=request.exchange,
            market=request.market,
        )

        return DownloadedDailyArchive(
            request=request,
            source_url=source_url,
            checksum_url=checksum_url,
            raw_zip_path=raw_path,
            checksum_path=checksum_file_path,
            extracted_csv_path=extracted_path,
            expected_sha256=expected_sha256,
            actual_sha256=actual_sha256,
            size_bytes=size_bytes if size_bytes != 0 else raw_path.stat().st_size,
            last_modified=last_modified,
            reused_existing_file=reused_existing_file,
        )

    def _extract_csv_to(
        self,
        raw_zip_path: Path,
        destination: Path,
    ) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            return destination
        with zipfile.ZipFile(raw_zip_path) as archive:
            members = archive.namelist()
            if len(members) != 1:
                raise ValueError(f"expected exactly one file in archive {raw_zip_path}, got {members}")
            member = members[0]
            with archive.open(member) as source:
                with destination.open("wb") as target:
                    shutil.copyfileobj(source, target, length=self.settings.download_chunk_size)
        return destination

    def _extract_csv(
        self,
        raw_zip_path: Path,
        symbol: str,
        dataset: str,
        year: int,
        month: int,
        interval: str | None,
        exchange: str,
        market: str,
    ) -> Path:
        destination = extracted_csv_path(
            symbol=symbol,
            dataset=dataset,
            year=year,
            month=month,
            interval=interval,
            exchange=exchange,
            market=market,
            root=self.settings.data_root,
        )
        return self._extract_csv_to(raw_zip_path, destination)

    def _extract_daily_csv(
        self,
        raw_zip_path: Path,
        symbol: str,
        dataset: str,
        year: int,
        month: int,
        day: int,
        interval: str | None,
        exchange: str,
        market: str,
    ) -> Path:
        destination = daily_extracted_csv_path(
            symbol=symbol,
            dataset=dataset,
            year=year,
            month=month,
            day=day,
            interval=interval,
            exchange=exchange,
            market=market,
            root=self.settings.data_root,
        )
        return self._extract_csv_to(raw_zip_path, destination)

    def extract_local_csv(self, request: MonthlyDownloadRequest) -> Path:
        raw_path = raw_archive_path(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            interval=request.interval,
            exchange=request.exchange,
            market=request.market,
            root=self.settings.data_root,
        )
        if not raw_path.exists():
            raise FileNotFoundError(f"raw archive not found for {request.symbol} {request.year:04d}-{request.month:02d}: {raw_path}")

        return self._extract_csv(
            raw_path,
            symbol=request.symbol,
            dataset=resolve_dataset(request.dataset).slug,
            year=request.year,
            month=request.month,
            interval=request.interval,
            exchange=request.exchange,
            market=request.market,
        )
