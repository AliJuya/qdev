from __future__ import annotations

from pathlib import Path

from qabyss.catalog.exchange_info import load_latest_exchange_info_document
from qabyss.catalog.manifest import MonthlyArchiveManifestEntry, read_manifest
from qabyss.catalog.symbol_status import load_symbol_metadata
from qabyss.catalog.universe import list_symbol_folders, load_universe, load_universe_symbols
from qabyss.config.settings import load_settings, normalize_market
from qabyss.core.request import DataRequest
from qabyss.engines.arrow import read_request, scan_request
from qabyss.provider.coverage import CoverageAPI
from qabyss.provider.agg_trades import (
    discover_local_agg_trade_months,
    locate_local_agg_trade_month,
)
from qabyss.provider.exports import export_ranked_day, export_ranked_snapshot
from qabyss.provider.gainers import GainerConfig, gainer_history, gainer_snapshot
from qabyss.provider.klines import (
    discover_local_kline_months,
    locate_local_kline_month,
)
from qabyss.provider.specs import ExportOutputSpec, KlineReadSpec, RankSpec, RankedDayExportSpec, RankedSnapshotExportSpec
from qabyss.utils.paths import manifest_path, raw_archive_path


class AbyssAPI:
    def __init__(self, data_root: Path | None = None, exchange: str = "binance", market: str = "usdm_futures") -> None:
        self.data_root = load_settings(data_root).data_root
        self.exchange = exchange
        self.market = normalize_market(market)
        self.coverage = CoverageAPI(self)

    def list_symbols(self) -> list[str]:
        return list_symbol_folders(exchange=self.exchange, market=self.market, root=self.data_root)

    def manifest_entries(self) -> list[MonthlyArchiveManifestEntry]:
        return read_manifest(manifest_path(exchange=self.exchange, market=self.market, root=self.data_root))

    def exchange_symbols(self) -> list[dict[str, object]]:
        document = load_latest_exchange_info_document(exchange=self.exchange, market=self.market, root=self.data_root)
        return document["symbols"]

    def load_universe(self, universe_name: str) -> dict[str, object]:
        return load_universe(
            universe_name=universe_name,
            exchange=self.exchange,
            market=self.market,
            root=self.data_root,
        )

    def symbols_in_universe(self, universe_name: str) -> list[str]:
        return load_universe_symbols(
            universe_name,
            exchange=self.exchange,
            market=self.market,
            root=self.data_root,
        )

    def active_symbols(self) -> list[str]:
        return self.symbols_in_universe("active")

    def downloader_symbols(self) -> list[str]:
        return self.symbols_in_universe("downloader")

    def historical_download_symbols(self) -> list[str]:
        return self.symbols_in_universe("historical_download")

    def available_klines_months(self, symbol: str, interval: str) -> list[str]:
        months = discover_local_kline_months(
            root=self.data_root,
            symbol=symbol.upper(),
            interval=interval,
            exchange=self.exchange,
            market=self.market,
        )
        return [month.year_month.to_key() for month in months]

    def available_agg_trades_months(self, symbol: str) -> list[str]:
        months = discover_local_agg_trade_months(
            root=self.data_root,
            symbol=symbol.upper(),
            exchange=self.exchange,
            market=self.market,
        )
        return [month.year_month.to_key() for month in months]

    def symbol_metadata(self, symbol: str) -> dict[str, object]:
        return load_symbol_metadata(
            symbol,
            exchange=self.exchange,
            market=self.market,
            root=self.data_root,
        )

    def symbol_metadata_contract(self, symbol: str):
        from qabyss.provider.syntheke import symbol_metadata_to_contract

        return symbol_metadata_to_contract(
            self.symbol_metadata(symbol),
            exchange=self.exchange,
            market=self.market,
        )

    def universe_membership_contracts(self, symbol: str):
        from qabyss.provider.syntheke import _metadata_as_of_time, universe_memberships_to_contracts

        metadata = self.symbol_metadata(symbol)
        return universe_memberships_to_contracts(metadata, as_of_time=_metadata_as_of_time(metadata))

    def symbol_status(self, symbol: str) -> dict[str, object]:
        metadata = self.symbol_metadata(symbol)
        return {
            "symbol": metadata.get("symbol"),
            "current_status": metadata.get("current_status"),
            "is_active": metadata.get("is_active"),
            "is_pending": metadata.get("is_pending"),
            "is_settling": metadata.get("is_settling"),
            "is_removed_or_delisted": metadata.get("is_removed_or_delisted"),
            "universe_memberships": metadata.get("universe_memberships", []),
            "metadata_as_of_date": metadata.get("metadata_as_of_date"),
            "metadata_last_updated_at_utc": metadata.get("metadata_last_updated_at_utc"),
            "data_state_last_updated_at_utc": metadata.get("data_state_last_updated_at_utc"),
            "data_coverage": metadata.get("data_coverage", {}),
        }

    def latest_data_timestamp(
        self,
        symbol: str,
        *,
        dataset: str = "klines",
        interval: str | None = None,
    ) -> int | None:
        metadata = self.symbol_metadata(symbol)
        coverage = metadata.get("data_coverage", {})
        if not isinstance(coverage, dict):
            return None
        if coverage.get("latest_data_dataset") != dataset:
            return None
        if interval is not None and coverage.get("latest_data_interval") != interval:
            return None
        value = coverage.get("latest_data_timestamp")
        return None if value is None else int(value)

    def scan(self, request: DataRequest | None = None, /, **kwargs):
        resolved_request = _coerce_data_request(request, **kwargs)
        return scan_request(
            root=self.data_root,
            exchange=self.exchange,
            market=self.market,
            request=resolved_request,
        )

    def read(self, request: DataRequest | None = None, /, **kwargs):
        resolved_request = _coerce_data_request(request, **kwargs)
        return read_request(
            root=self.data_root,
            exchange=self.exchange,
            market=self.market,
            request=resolved_request,
        )

    def read_klines(
        self,
        symbol: str,
        interval: str,
        *,
        start: object | None = None,
        end: object | None = None,
        columns: tuple[str, ...] | list[str] | None = None,
        timestamp_mode: str = "datetime",
        numeric_mode: str = "float64",
    ):
        return self.read(
            dataset="klines",
            symbols=symbol,
            interval=interval,
            start=start,
            end=end,
            columns=columns,
            engine="arrow",
            output="pandas",
            timestamp_mode=timestamp_mode,
            numeric_mode=numeric_mode,
            include_symbol_column=False,
        )

    def read_klines_contracts(
        self,
        symbol: str,
        interval: str,
        *,
        start: object | None = None,
        end: object | None = None,
    ):
        from qabyss.provider.syntheke import frame_to_kline_contracts, required_kline_columns

        frame = self.read_klines(
            symbol,
            interval,
            start=start,
            end=end,
            columns=required_kline_columns(),
            timestamp_mode="datetime",
            numeric_mode="float64",
        )
        return frame_to_kline_contracts(
            frame,
            exchange=self.exchange,
            market=self.market,
            interval=interval,
            default_symbol=symbol,
        )

    def read_klines_many(
        self,
        symbols: list[str],
        interval: str,
        *,
        start: object | None = None,
        end: object | None = None,
        columns: tuple[str, ...] | list[str] | None = None,
        timestamp_mode: str = "datetime",
        numeric_mode: str = "float64",
    ):
        return self.read(
            dataset="klines",
            symbols=symbols,
            interval=interval,
            start=start,
            end=end,
            columns=columns,
            engine="arrow",
            output="pandas",
            timestamp_mode=timestamp_mode,
            numeric_mode=numeric_mode,
            include_symbol_column=True,
        )

    def read_klines_many_contracts(
        self,
        symbols: list[str],
        interval: str,
        *,
        start: object | None = None,
        end: object | None = None,
    ):
        from qabyss.provider.syntheke import frame_to_kline_contracts, required_kline_columns

        frame = self.read_klines_many(
            symbols,
            interval,
            start=start,
            end=end,
            columns=required_kline_columns(),
            timestamp_mode="datetime",
            numeric_mode="float64",
        )
        return frame_to_kline_contracts(
            frame,
            exchange=self.exchange,
            market=self.market,
            interval=interval,
        )

    def read_agg_trades(
        self,
        symbol: str,
        *,
        start: object | None = None,
        end: object | None = None,
        columns: tuple[str, ...] | list[str] | None = None,
        timestamp_mode: str = "datetime",
        numeric_mode: str = "float64",
    ):
        return self.read(
            dataset="agg_trades",
            symbols=symbol,
            start=start,
            end=end,
            columns=columns,
            engine="arrow",
            output="pandas",
            timestamp_mode=timestamp_mode,
            numeric_mode=numeric_mode,
            include_symbol_column=False,
        )

    def read_agg_trades_many(
        self,
        symbols: list[str],
        *,
        start: object | None = None,
        end: object | None = None,
        columns: tuple[str, ...] | list[str] | None = None,
        timestamp_mode: str = "datetime",
        numeric_mode: str = "float64",
    ):
        return self.read(
            dataset="agg_trades",
            symbols=symbols,
            start=start,
            end=end,
            columns=columns,
            engine="arrow",
            output="pandas",
            timestamp_mode=timestamp_mode,
            numeric_mode=numeric_mode,
            include_symbol_column=True,
        )

    def gainer_snapshot(
        self,
        *,
        timestamp,
        universe: str = "historical_download",
        symbols: list[str] | None = None,
        interval: str = "1m",
        top_n: int | None = None,
        min_coverage_ratio: float = 0.98,
    ):
        return gainer_snapshot(
            self,
            timestamp=timestamp,
            universe=universe,
            symbols=symbols,
            config=GainerConfig(
                interval=interval,
                top_n=top_n,
                min_coverage_ratio=min_coverage_ratio,
            ),
        )

    def gainer_history(
        self,
        *,
        start,
        end,
        universe: str = "historical_download",
        symbols: list[str] | None = None,
        interval: str = "1m",
        top_n: int | None = None,
        min_coverage_ratio: float = 0.98,
    ):
        return gainer_history(
            self,
            start=start,
            end=end,
            universe=universe,
            symbols=symbols,
            config=GainerConfig(
                interval=interval,
                top_n=top_n,
                min_coverage_ratio=min_coverage_ratio,
            ),
        )

    def export_ranked_day(
        self,
        *,
        date,
        output_dir: Path | str,
        universe: str = "historical_download",
        symbols: list[str] | None = None,
        interval: str = "1m",
        top_n: int | None = None,
        min_coverage_ratio: float = 0.98,
        output_format: str = "parquet",
        columns: tuple[str, ...] | list[str] | None = None,
        timestamp_mode: str = "datetime",
        numeric_mode: str = "float64",
        anchor_timestamp=None,
        overwrite: bool = False,
    ):
        return export_ranked_day(
            self,
            RankedDayExportSpec(
                date=date,
                read=KlineReadSpec(
                    interval=interval,
                    columns=None if columns is None else tuple(columns),
                    timestamp_mode=timestamp_mode,
                    numeric_mode=numeric_mode,
                ),
                rank=RankSpec.from_inputs(
                    interval=interval,
                    universe=universe,
                    symbols=symbols,
                    top_n=top_n,
                    min_coverage_ratio=min_coverage_ratio,
                ),
                output=ExportOutputSpec(
                    output_dir=Path(output_dir),
                    format=output_format,
                    overwrite=overwrite,
                ),
                anchor_timestamp=anchor_timestamp,
            ),
        )

    def export_ranked_snapshot(
        self,
        *,
        timestamp,
        output_dir: Path | str,
        universe: str = "historical_download",
        symbols: list[str] | None = None,
        interval: str = "1m",
        top_n: int | None = None,
        min_coverage_ratio: float = 0.98,
        output_format: str = "parquet",
        overwrite: bool = False,
    ):
        return export_ranked_snapshot(
            self,
            RankedSnapshotExportSpec(
                timestamp=timestamp,
                rank=RankSpec.from_inputs(
                    interval=interval,
                    universe=universe,
                    symbols=symbols,
                    top_n=top_n,
                    min_coverage_ratio=min_coverage_ratio,
                ),
                output=ExportOutputSpec(
                    output_dir=Path(output_dir),
                    format=output_format,
                    overwrite=overwrite,
                ),
            ),
        )

    def locate_raw_month(
        self,
        symbol: str,
        dataset: str,
        year: int,
        month: int,
        interval: str | None = None,
    ) -> Path:
        return raw_archive_path(
            symbol=symbol,
            dataset=dataset,
            year=year,
            month=month,
            interval=interval,
            exchange=self.exchange,
            market=self.market,
            root=self.data_root,
        )

    def locate_klines_month(self, symbol: str, interval: str, year: int, month: int) -> Path:
        return locate_local_kline_month(
            root=self.data_root,
            symbol=symbol.upper(),
            interval=interval,
            year=year,
            month=month,
            exchange=self.exchange,
            market=self.market,
        )

    def locate_agg_trades_month(self, symbol: str, year: int, month: int) -> Path:
        return locate_local_agg_trade_month(
            root=self.data_root,
            symbol=symbol.upper(),
            year=year,
            month=month,
            exchange=self.exchange,
            market=self.market,
        )


def _coerce_data_request(request: DataRequest | None = None, **kwargs) -> DataRequest:
    if request is not None:
        if kwargs:
            unexpected = ", ".join(sorted(kwargs))
            raise ValueError(f"cannot combine a DataRequest with keyword arguments: {unexpected}")
        return request
    if "dataset" not in kwargs:
        raise ValueError("dataset is required when a DataRequest is not provided")
    return DataRequest.from_inputs(**kwargs)
