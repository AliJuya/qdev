from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from qabyss.core.request import DataRequest
    from qabyss.core.result import DataScanResult


ArrowScanner = Callable[[Path | None, str, str, "DataRequest", "DatasetSpec"], "DataScanResult"]


@dataclass(frozen=True)
class DatasetSpec:
    name: str
    source_name: str
    path_name: str
    requires_interval: bool
    description: str
    time_column: str
    default_columns: tuple[str, ...]
    supported_columns: tuple[str, ...]
    sort_columns: tuple[str, ...]
    primary_key: tuple[str, ...]
    partition_columns: tuple[str, ...] = ("exchange", "market", "symbol", "year", "month")
    schema: Any = None
    price_columns: tuple[str, ...] = ()
    quantity_columns: tuple[str, ...] = ()
    virtual_columns: tuple[str, ...] = ("symbol",)
    arrow_scanner: ArrowScanner | None = None
    requires_symbols: bool = True

    @property
    def slug(self) -> str:
        return self.name

    def build_filename_stem(self, symbol: str, year: int, month: int, interval: str | None = None) -> str:
        if self.requires_interval:
            if interval is None:
                raise ValueError(f"dataset '{self.name}' requires an interval")
            return f"{symbol}-{interval}-{year:04d}-{month:02d}"
        return f"{symbol}-{self.source_name}-{year:04d}-{month:02d}"

    def validate_request(self, request: "DataRequest") -> None:
        if self.requires_interval and request.interval is None:
            raise ValueError(f"dataset '{self.name}' requires an interval")
        if self.requires_symbols and not request.symbols:
            raise ValueError(f"dataset '{self.name}' requires at least one symbol")
        if request.columns is None:
            return
        unsupported = [
            column
            for column in request.columns
            if column not in self.supported_columns and column not in self.virtual_columns
        ]
        if unsupported:
            supported = ", ".join((*self.supported_columns, *self.virtual_columns))
            raise ValueError(f"unsupported columns for dataset '{self.name}': {unsupported}. supported columns: {supported}")
