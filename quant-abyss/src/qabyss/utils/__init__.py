from __future__ import annotations

from importlib import import_module


__all__ = [
    "YearMonth",
    "canonical_month_path",
    "checksum_path",
    "data_root",
    "dataset_root",
    "exchange_info_normalized_path",
    "exchange_info_raw_path",
    "extracted_csv_path",
    "manifest_path",
    "market_root",
    "parse_binance_checksum",
    "raw_archive_path",
    "sha256_file",
    "symbol_meta_root",
    "symbol_metadata_path",
    "symbol_metadata_snapshot_path",
    "symbol_root",
    "universe_file_path",
    "universe_snapshot_path",
]

_EXPORT_MODULES = {
    "YearMonth": "qabyss.utils.time",
    "parse_binance_checksum": "qabyss.utils.hashing",
    "sha256_file": "qabyss.utils.hashing",
    "canonical_month_path": "qabyss.utils.paths",
    "checksum_path": "qabyss.utils.paths",
    "data_root": "qabyss.utils.paths",
    "dataset_root": "qabyss.utils.paths",
    "exchange_info_normalized_path": "qabyss.utils.paths",
    "exchange_info_raw_path": "qabyss.utils.paths",
    "extracted_csv_path": "qabyss.utils.paths",
    "manifest_path": "qabyss.utils.paths",
    "market_root": "qabyss.utils.paths",
    "raw_archive_path": "qabyss.utils.paths",
    "symbol_meta_root": "qabyss.utils.paths",
    "symbol_metadata_path": "qabyss.utils.paths",
    "symbol_metadata_snapshot_path": "qabyss.utils.paths",
    "symbol_root": "qabyss.utils.paths",
    "universe_file_path": "qabyss.utils.paths",
    "universe_snapshot_path": "qabyss.utils.paths",
}


def __getattr__(name: str):
    try:
        module_name = _EXPORT_MODULES[name]
    except KeyError as exc:
        raise AttributeError(name) from exc
    module = import_module(module_name)
    value = getattr(module, name)
    globals()[name] = value
    return value
