from pathlib import Path

from qabyss.utils.paths import canonical_month_path, checksum_path, manifest_path, raw_archive_path


def test_raw_archive_path_for_klines(tmp_path: Path) -> None:
    path = raw_archive_path(
        symbol="btcusdt",
        dataset="klines",
        year=2024,
        month=1,
        interval="1m",
        root=tmp_path,
    )
    assert path == tmp_path / "binance" / "usdm_futures" / "BTCUSDT" / "klines" / "1m" / "raw" / "BTCUSDT-1m-2024-01.zip"


def test_market_aliases_normalize_to_usdm_futures_path(tmp_path: Path) -> None:
    path = raw_archive_path(
        symbol="btcusdt",
        dataset="klines",
        year=2024,
        month=1,
        interval="1m",
        market="usdt_m",
        root=tmp_path,
    )
    assert path == tmp_path / "binance" / "usdm_futures" / "BTCUSDT" / "klines" / "1m" / "raw" / "BTCUSDT-1m-2024-01.zip"


def test_checksum_path_for_agg_trades(tmp_path: Path) -> None:
    path = checksum_path(
        symbol="ethusdt",
        dataset="aggTrades",
        year=2024,
        month=2,
        root=tmp_path,
    )
    assert path == tmp_path / "binance" / "usdm_futures" / "ETHUSDT" / "aggTrades" / "raw" / "ETHUSDT-aggTrades-2024-02.zip.CHECKSUM"


def test_canonical_month_path_uses_monthly_file_layout(tmp_path: Path) -> None:
    path = canonical_month_path(
        symbol="ethusdt",
        dataset="klines",
        year=2025,
        month=12,
        interval="1h",
        root=tmp_path,
    )
    assert path == tmp_path / "binance" / "usdm_futures" / "ETHUSDT" / "klines" / "1h" / "parquet" / "2025" / "12.parquet"


def test_manifest_path_is_centralized_per_market(tmp_path: Path) -> None:
    assert manifest_path(root=tmp_path) == tmp_path / "binance" / "usdm_futures" / "_manifest" / "monthly_downloads.jsonl"
