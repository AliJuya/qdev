from __future__ import annotations

import datetime as dt
import re
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

from qabyss.config.datasets import resolve_dataset
from qabyss.config.settings import get_market_definition, load_settings
from qabyss.sources.base import RemoteFileInfo
from qabyss.utils.time import YearMonth


BINANCE_VISION_S3_BUCKET_URL = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
S3_XML_NAMESPACE = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
ARCHIVE_SYMBOL_RE = re.compile(r"^[A-Z0-9]+USDT$")


def build_vision_monthly_klines_prefix(market: str = "usdm_futures") -> str:
    definition = get_market_definition(market)
    return f"data/futures/{definition.binance_vision_segment}/monthly/klines/"


def build_vision_monthly_dataset_prefix(
    symbol: str,
    dataset: str,
    interval: str | None = None,
    market: str = "usdm_futures",
) -> str:
    definition = get_market_definition(market)
    dataset_definition = resolve_dataset(dataset)
    normalized_symbol = symbol.upper()
    if dataset_definition.requires_interval:
        if interval is None:
            raise ValueError(f"dataset '{dataset}' requires an interval")
        return (
            f"data/futures/{definition.binance_vision_segment}/monthly/"
            f"{dataset_definition.source_name}/{normalized_symbol}/{interval}/"
        )
    return (
        f"data/futures/{definition.binance_vision_segment}/monthly/"
        f"{dataset_definition.source_name}/{normalized_symbol}/"
    )


def build_vision_daily_dataset_prefix(
    symbol: str,
    dataset: str,
    interval: str | None = None,
    market: str = "usdm_futures",
) -> str:
    definition = get_market_definition(market)
    dataset_definition = resolve_dataset(dataset)
    normalized_symbol = symbol.upper()
    if dataset_definition.requires_interval:
        if interval is None:
            raise ValueError(f"dataset '{dataset}' requires an interval")
        return (
            f"data/futures/{definition.binance_vision_segment}/daily/"
            f"{dataset_definition.source_name}/{normalized_symbol}/{interval}/"
        )
    return (
        f"data/futures/{definition.binance_vision_segment}/daily/"
        f"{dataset_definition.source_name}/{normalized_symbol}/"
    )


def build_vision_listing_url(
    *,
    prefix: str,
    delimiter: str | None = "/",
    continuation_token: str | None = None,
    max_keys: int = 1000,
) -> str:
    query = {
        "list-type": "2",
        "prefix": prefix,
        "max-keys": str(max_keys),
    }
    if delimiter is not None:
        query["delimiter"] = delimiter
    if continuation_token is not None:
        query["continuation-token"] = continuation_token
    return f"{BINANCE_VISION_S3_BUCKET_URL}?{urlencode(query)}"


def is_valid_archive_symbol(symbol: str) -> bool:
    return symbol.isascii() and ARCHIVE_SYMBOL_RE.fullmatch(symbol) is not None


def filter_archive_symbols(symbols: list[str]) -> list[str]:
    return sorted({symbol for symbol in symbols if is_valid_archive_symbol(symbol)})


class BinanceVisionClient:
    def __init__(
        self,
        timeout_seconds: int | None = None,
        chunk_size: int | None = None,
        max_retries: int = 3,
        retry_backoff_seconds: float = 1.0,
    ) -> None:
        settings = load_settings()
        self.timeout_seconds = timeout_seconds or settings.request_timeout_seconds
        self.chunk_size = chunk_size or settings.download_chunk_size
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds

    def head(self, url: str) -> RemoteFileInfo:
        request = urllib.request.Request(url, method="HEAD")
        return self._retry_url_operation(
            lambda: self._read_head_response(url, request),
            operation=f"HEAD {url}",
        )

    def fetch_text(self, url: str) -> str:
        return self._retry_url_operation(
            lambda: self._read_text_response(url),
            operation=f"GET {url}",
        )

    def fetch_xml(self, url: str) -> ET.Element:
        return self._retry_url_operation(
            lambda: self._read_xml_response(url),
            operation=f"GET {url}",
        )

    def download_file(self, url: str, destination: Path) -> RemoteFileInfo:
        destination.parent.mkdir(parents=True, exist_ok=True)
        temp_path = destination.with_suffix(destination.suffix + ".part")
        return self._retry_url_operation(
            lambda: self._download_with_tempfile(url, destination, temp_path),
            operation=f"DOWNLOAD {url}",
        )

    def _retry_url_operation(self, operation_fn, *, operation: str):
        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 2):
            try:
                return operation_fn()
            except (TimeoutError, urllib.error.URLError, OSError) as exc:
                last_error = exc
                if attempt > self.max_retries:
                    break
                time.sleep(self.retry_backoff_seconds * attempt)
        assert last_error is not None
        raise urllib.error.URLError(f"{operation} failed after {self.max_retries + 1} attempts: {last_error}") from last_error

    def _read_head_response(self, url: str, request: urllib.request.Request) -> RemoteFileInfo:
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            length = response.headers.get("Content-Length")
            return RemoteFileInfo(
                url=url,
                content_length=int(length) if length is not None else None,
                last_modified=response.headers.get("Last-Modified"),
            )

    def _read_text_response(self, url: str) -> str:
        with urllib.request.urlopen(url, timeout=self.timeout_seconds) as response:
            return response.read().decode("utf-8")

    def _read_xml_response(self, url: str) -> ET.Element:
        with urllib.request.urlopen(url, timeout=self.timeout_seconds) as response:
            return ET.fromstring(response.read())

    def _download_with_tempfile(self, url: str, destination: Path, temp_path: Path) -> RemoteFileInfo:
        try:
            with urllib.request.urlopen(url, timeout=self.timeout_seconds) as response:
                with temp_path.open("wb") as handle:
                    shutil.copyfileobj(response, handle, length=self.chunk_size)
                length = response.headers.get("Content-Length")
                last_modified = response.headers.get("Last-Modified")
            temp_path.replace(destination)
            return RemoteFileInfo(
                url=url,
                content_length=int(length) if length is not None else None,
                last_modified=last_modified,
            )
        except Exception:
            if temp_path.exists():
                temp_path.unlink()
            raise

    def list_common_prefixes(self, *, prefix: str, delimiter: str = "/", max_keys: int = 1000) -> list[str]:
        prefixes: list[str] = []
        continuation_token: str | None = None

        while True:
            url = build_vision_listing_url(
                prefix=prefix,
                delimiter=delimiter,
                continuation_token=continuation_token,
                max_keys=max_keys,
            )
            root = self.fetch_xml(url)
            prefixes.extend(
                node.text
                for node in root.findall("s3:CommonPrefixes/s3:Prefix", S3_XML_NAMESPACE)
                if node.text is not None
            )

            is_truncated = root.findtext("s3:IsTruncated", namespaces=S3_XML_NAMESPACE)
            if is_truncated != "true":
                break
            continuation_token = root.findtext("s3:NextContinuationToken", namespaces=S3_XML_NAMESPACE)
            if not continuation_token:
                break

        return prefixes

    def list_object_keys(self, *, prefix: str, suffix: str | None = None, max_keys: int = 1000) -> list[str]:
        keys: list[str] = []
        continuation_token: str | None = None

        while True:
            url = build_vision_listing_url(
                prefix=prefix,
                delimiter=None,
                continuation_token=continuation_token,
                max_keys=max_keys,
            )
            root = self.fetch_xml(url)
            for node in root.findall("s3:Contents/s3:Key", S3_XML_NAMESPACE):
                if node.text is None:
                    continue
                if suffix is not None and not node.text.endswith(suffix):
                    continue
                keys.append(node.text)

            is_truncated = root.findtext("s3:IsTruncated", namespaces=S3_XML_NAMESPACE)
            if is_truncated != "true":
                break
            continuation_token = root.findtext("s3:NextContinuationToken", namespaces=S3_XML_NAMESPACE)
            if not continuation_token:
                break

        return keys

    def discover_archive_klines_symbols(self, market: str = "usdm_futures") -> list[str]:
        base_prefix = build_vision_monthly_klines_prefix(market)
        prefixes = self.list_common_prefixes(prefix=base_prefix, delimiter="/")
        symbols = [
            common_prefix.removeprefix(base_prefix).removesuffix("/")
            for common_prefix in prefixes
            if common_prefix.startswith(base_prefix)
        ]
        return filter_archive_symbols(symbols)

    def discover_available_monthly_archives(
        self,
        *,
        symbol: str,
        dataset: str,
        interval: str | None = None,
        market: str = "usdm_futures",
    ) -> list[YearMonth]:
        dataset_definition = resolve_dataset(dataset)
        normalized_symbol = symbol.upper()
        prefix = build_vision_monthly_dataset_prefix(
            normalized_symbol,
            dataset,
            interval=interval,
            market=market,
        )
        keys = self.list_object_keys(prefix=prefix, suffix=".zip")
        if dataset_definition.requires_interval:
            assert interval is not None
            filename_pattern = re.compile(
                rf"^{re.escape(normalized_symbol)}-{re.escape(interval)}-(?P<year>\d{{4}})-(?P<month>\d{{2}})\.zip$"
            )
        else:
            filename_pattern = re.compile(
                rf"^{re.escape(normalized_symbol)}-{re.escape(dataset_definition.source_name)}-(?P<year>\d{{4}})-(?P<month>\d{{2}})\.zip$"
            )

        months: list[YearMonth] = []
        for key in keys:
            filename = key.rsplit("/", maxsplit=1)[-1]
            match = filename_pattern.match(filename)
            if match is None:
                continue
            months.append(YearMonth(int(match.group("year")), int(match.group("month"))))
        return sorted(set(months))

    def discover_available_daily_archives(
        self,
        *,
        symbol: str,
        dataset: str,
        interval: str | None = None,
        market: str = "usdm_futures",
    ) -> list[dt.date]:
        dataset_definition = resolve_dataset(dataset)
        normalized_symbol = symbol.upper()
        prefix = build_vision_daily_dataset_prefix(
            normalized_symbol,
            dataset,
            interval=interval,
            market=market,
        )
        keys = self.list_object_keys(prefix=prefix, suffix=".zip")
        if dataset_definition.requires_interval:
            assert interval is not None
            filename_pattern = re.compile(
                rf"^{re.escape(normalized_symbol)}-{re.escape(interval)}-(?P<year>\d{{4}})-(?P<month>\d{{2}})-(?P<day>\d{{2}})\.zip$"
            )
        else:
            filename_pattern = re.compile(
                rf"^{re.escape(normalized_symbol)}-{re.escape(dataset_definition.source_name)}-(?P<year>\d{{4}})-(?P<month>\d{{2}})-(?P<day>\d{{2}})\.zip$"
            )

        days: list[dt.date] = []
        for key in keys:
            filename = key.rsplit("/", maxsplit=1)[-1]
            match = filename_pattern.match(filename)
            if match is None:
                continue
            days.append(
                dt.date(
                    int(match.group("year")),
                    int(match.group("month")),
                    int(match.group("day")),
                )
            )
        return sorted(set(days))
