from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Sequence


DataEngine = Literal["arrow"]
DataOutput = Literal["pandas", "arrow"]
NumericMode = Literal["float64", "decimal", "scaled_int"]
TimestampMode = Literal["datetime", "ms"]


@dataclass(frozen=True)
class DataRequest:
    dataset: str
    symbols: tuple[str, ...] = ()
    start: Any = None
    end: Any = None
    interval: str | None = None
    columns: tuple[str, ...] | None = None
    engine: DataEngine = "arrow"
    output: DataOutput = "pandas"
    numeric_mode: NumericMode = "float64"
    timestamp_mode: TimestampMode = "datetime"
    include_symbol_column: bool | None = None

    def __post_init__(self) -> None:
        if not self.dataset:
            raise ValueError("dataset is required")
        if self.engine != "arrow":
            raise ValueError(f"unsupported engine for this milestone: {self.engine}")
        if self.output not in {"pandas", "arrow"}:
            raise ValueError(f"unsupported output mode: {self.output}")
        if self.numeric_mode not in {"float64", "decimal", "scaled_int"}:
            raise ValueError(f"unsupported numeric_mode: {self.numeric_mode}")
        if self.timestamp_mode not in {"datetime", "ms"}:
            raise ValueError(f"unsupported timestamp_mode: {self.timestamp_mode}")

    @classmethod
    def from_inputs(
        cls,
        *,
        dataset: str,
        symbols: str | Sequence[str] | None = None,
        start: Any = None,
        end: Any = None,
        interval: str | None = None,
        columns: Sequence[str] | None = None,
        engine: DataEngine = "arrow",
        output: DataOutput = "pandas",
        numeric_mode: NumericMode = "float64",
        timestamp_mode: TimestampMode = "datetime",
        include_symbol_column: bool | None = None,
    ) -> DataRequest:
        normalized_columns = None if columns is None else tuple(columns)
        return cls(
            dataset=str(dataset),
            symbols=_normalize_symbols(symbols),
            start=start,
            end=end,
            interval=interval,
            columns=normalized_columns,
            engine=engine,
            output=output,
            numeric_mode=numeric_mode,
            timestamp_mode=timestamp_mode,
            include_symbol_column=include_symbol_column,
        )

    @property
    def wants_symbol_column(self) -> bool:
        if self.include_symbol_column is not None:
            return self.include_symbol_column
        return len(self.symbols) != 1


def _normalize_symbols(symbols: str | Sequence[str] | None) -> tuple[str, ...]:
    if symbols is None:
        return ()
    if isinstance(symbols, str):
        return (symbols.upper(),)
    seen: set[str] = set()
    normalized: list[str] = []
    for symbol in symbols:
        normalized_symbol = str(symbol).upper()
        if normalized_symbol in seen:
            continue
        seen.add(normalized_symbol)
        normalized.append(normalized_symbol)
    return tuple(normalized)
