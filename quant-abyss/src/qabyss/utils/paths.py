from __future__ import annotations

from pathlib import Path

from qabyss.config.datasets import resolve_dataset
from qabyss.config.settings import load_settings, normalize_market


def data_root(root: Path | None = None) -> Path:
    return load_settings(root).data_root


def market_root(exchange: str = "binance", market: str = "usdm_futures", root: Path | None = None) -> Path:
    return data_root(root) / exchange / normalize_market(market)


def symbol_root(symbol: str, exchange: str = "binance", market: str = "usdm_futures", root: Path | None = None) -> Path:
    return market_root(exchange=exchange, market=market, root=root) / symbol.upper()


def dataset_root(
    symbol: str,
    dataset: str,
    interval: str | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    definition = resolve_dataset(dataset)
    base = symbol_root(symbol=symbol, exchange=exchange, market=market, root=root) / definition.path_name
    if definition.requires_interval:
        if interval is None:
            raise ValueError(f"dataset '{dataset}' requires an interval")
        return base / interval
    return base


def raw_archive_path(
    symbol: str,
    dataset: str,
    year: int,
    month: int,
    interval: str | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    definition = resolve_dataset(dataset)
    filename = f"{definition.build_filename_stem(symbol.upper(), year, month, interval)}.zip"
    return dataset_root(
        symbol=symbol,
        dataset=dataset,
        interval=interval,
        exchange=exchange,
        market=market,
        root=root,
    ) / "raw" / filename


def checksum_path(
    symbol: str,
    dataset: str,
    year: int,
    month: int,
    interval: str | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    return raw_archive_path(
        symbol=symbol,
        dataset=dataset,
        year=year,
        month=month,
        interval=interval,
        exchange=exchange,
        market=market,
        root=root,
    ).with_suffix(".zip.CHECKSUM")


def daily_raw_archive_path(
    symbol: str,
    dataset: str,
    year: int,
    month: int,
    day: int,
    interval: str | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    definition = resolve_dataset(dataset)
    if definition.requires_interval:
        if interval is None:
            raise ValueError(f"dataset '{dataset}' requires an interval")
        filename = f"{symbol.upper()}-{interval}-{year:04d}-{month:02d}-{day:02d}.zip"
    else:
        filename = f"{symbol.upper()}-{definition.source_name}-{year:04d}-{month:02d}-{day:02d}.zip"
    return dataset_root(
        symbol=symbol,
        dataset=dataset,
        interval=interval,
        exchange=exchange,
        market=market,
        root=root,
    ) / "raw_daily" / f"{year:04d}" / f"{month:02d}" / filename


def daily_checksum_path(
    symbol: str,
    dataset: str,
    year: int,
    month: int,
    day: int,
    interval: str | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    return daily_raw_archive_path(
        symbol=symbol,
        dataset=dataset,
        year=year,
        month=month,
        day=day,
        interval=interval,
        exchange=exchange,
        market=market,
        root=root,
    ).with_suffix(".zip.CHECKSUM")


def extracted_csv_path(
    symbol: str,
    dataset: str,
    year: int,
    month: int,
    interval: str | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    definition = resolve_dataset(dataset)
    filename = f"{definition.build_filename_stem(symbol.upper(), year, month, interval)}.csv"
    return dataset_root(
        symbol=symbol,
        dataset=dataset,
        interval=interval,
        exchange=exchange,
        market=market,
        root=root,
    ) / "extracted" / filename


def daily_extracted_csv_path(
    symbol: str,
    dataset: str,
    year: int,
    month: int,
    day: int,
    interval: str | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    definition = resolve_dataset(dataset)
    if definition.requires_interval:
        if interval is None:
            raise ValueError(f"dataset '{dataset}' requires an interval")
        filename = f"{symbol.upper()}-{interval}-{year:04d}-{month:02d}-{day:02d}.csv"
    else:
        filename = f"{symbol.upper()}-{definition.source_name}-{year:04d}-{month:02d}-{day:02d}.csv"
    return dataset_root(
        symbol=symbol,
        dataset=dataset,
        interval=interval,
        exchange=exchange,
        market=market,
        root=root,
    ) / "extracted_daily" / f"{year:04d}" / f"{month:02d}" / filename


def canonical_month_path(
    symbol: str,
    dataset: str,
    year: int,
    month: int,
    interval: str | None = None,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    return dataset_root(
        symbol=symbol,
        dataset=dataset,
        interval=interval,
        exchange=exchange,
        market=market,
        root=root,
    ) / "parquet" / f"{year:04d}" / f"{month:02d}.parquet"


def manifest_path(exchange: str = "binance", market: str = "usdm_futures", root: Path | None = None) -> Path:
    settings = load_settings(root)
    return market_root(exchange=exchange, market=market, root=root) / "_manifest" / settings.manifest_filename


def exchange_info_root(exchange: str = "binance", market: str = "usdm_futures", root: Path | None = None) -> Path:
    return market_root(exchange=exchange, market=market, root=root) / "_exchange_info"


def exchange_info_raw_dir(exchange: str = "binance", market: str = "usdm_futures", root: Path | None = None) -> Path:
    return exchange_info_root(exchange=exchange, market=market, root=root) / "raw"


def exchange_info_normalized_dir(
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    return exchange_info_root(exchange=exchange, market=market, root=root) / "normalized"


def exchange_info_raw_path(
    as_of_date: str,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    return exchange_info_raw_dir(exchange=exchange, market=market, root=root) / f"exchange_info_{as_of_date}.json"


def exchange_info_normalized_path(
    as_of_date: str,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    return exchange_info_normalized_dir(exchange=exchange, market=market, root=root) / f"exchange_symbols_{as_of_date}.json"


def universe_root(exchange: str = "binance", market: str = "usdm_futures", root: Path | None = None) -> Path:
    return market_root(exchange=exchange, market=market, root=root) / "_universe"


def universe_snapshot_dir(exchange: str = "binance", market: str = "usdm_futures", root: Path | None = None) -> Path:
    return universe_root(exchange=exchange, market=market, root=root) / "snapshots"


def universe_file_path(
    universe_name: str,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    return universe_root(exchange=exchange, market=market, root=root) / f"{universe_name}.json"


def universe_snapshot_path(
    as_of_date: str,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    return universe_snapshot_dir(exchange=exchange, market=market, root=root) / f"universe_{as_of_date}.json"


def symbol_meta_root(
    symbol: str,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    return symbol_root(symbol=symbol, exchange=exchange, market=market, root=root) / "_meta"


def symbol_metadata_path(
    symbol: str,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    return symbol_meta_root(symbol=symbol, exchange=exchange, market=market, root=root) / "symbol.json"


def symbol_metadata_snapshot_dir(
    symbol: str,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    return symbol_meta_root(symbol=symbol, exchange=exchange, market=market, root=root) / "snapshots"


def symbol_metadata_snapshot_path(
    symbol: str,
    as_of_date: str,
    exchange: str = "binance",
    market: str = "usdm_futures",
    root: Path | None = None,
) -> Path:
    return (
        symbol_metadata_snapshot_dir(symbol=symbol, exchange=exchange, market=market, root=root)
        / f"symbol_{as_of_date}.json"
    )
