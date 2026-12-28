from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

import pandas as pd

import qmyth.core.checks as checks
from qmyth.core.constants import (
    DATASET_FRAME_COLUMNS,
    DATASET_OPTIONAL_COLUMNS,
    DATASET_REQUIRED_COLUMNS,
    DATASET_SORT_COLUMNS,
    DATASET_TIME_COLUMN,
    QABYSS_ATTR_KEY,
    QMYTH_ATTR_KEY,
    SYMBOL_COLUMN,
)
from qmyth.core.errors import DataContractError
from qmyth.core.types import DatasetName


@dataclass(frozen=True)
class FrameContract:
    dataset: DatasetName
    time_column: str
    required_columns: tuple[str, ...]
    optional_columns: tuple[str, ...]
    symbol_column: str = SYMBOL_COLUMN
    sort_columns: tuple[str, str] = field(default_factory=tuple)

    @property
    def allowed_columns(self) -> tuple[str, ...]:
        return DATASET_FRAME_COLUMNS[self.dataset]


@dataclass(frozen=True)
class FeatureContext:
    dataset: DatasetName
    source: str = "manual"
    exchange: str | None = None
    market: str | None = None
    interval: str | None = None
    symbol: str | None = None
    timestamp_mode: str | None = None
    numeric_mode: str | None = None
    start_ms: int | None = None
    end_ms: int | None = None
    attrs: Mapping[str, Any] = field(default_factory=dict)
    extra: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_frame(
        cls,
        frame: pd.DataFrame,
        *,
        dataset: DatasetName,
        source: str = "manual",
    ) -> FeatureContext:
        qabyss_attrs = frame.attrs.get(QABYSS_ATTR_KEY, {})
        if not isinstance(qabyss_attrs, Mapping):
            qabyss_attrs = {}
        symbol = None
        if SYMBOL_COLUMN in frame.columns and not frame.empty:
            symbol_values = frame[SYMBOL_COLUMN].dropna().astype(str).str.upper().unique().tolist()
            if len(symbol_values) == 1:
                symbol = symbol_values[0]
        if symbol is None:
            attr_symbol = qabyss_attrs.get("symbol")
            symbol = None if attr_symbol is None else str(attr_symbol).upper()
        return cls(
            dataset=dataset,
            source=source,
            exchange=_optional_str(qabyss_attrs.get("exchange")),
            market=_optional_str(qabyss_attrs.get("market")),
            interval=_optional_str(qabyss_attrs.get("interval")),
            symbol=symbol,
            timestamp_mode=_optional_str(qabyss_attrs.get("timestamp_mode")),
            numeric_mode=_optional_str(qabyss_attrs.get("numeric_mode")),
            start_ms=_optional_int(qabyss_attrs.get("start_ms")),
            end_ms=_optional_int(qabyss_attrs.get("end_ms")),
            attrs=dict(frame.attrs),
            extra={"qabyss": dict(qabyss_attrs)},
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "dataset": self.dataset,
            "source": self.source,
            "exchange": self.exchange,
            "market": self.market,
            "interval": self.interval,
            "symbol": self.symbol,
            "timestamp_mode": self.timestamp_mode,
            "numeric_mode": self.numeric_mode,
            "start_ms": self.start_ms,
            "end_ms": self.end_ms,
        }


@dataclass(frozen=True)
class FeatureFrame:
    data: pd.DataFrame
    contract: FrameContract
    context: FeatureContext

    def __post_init__(self) -> None:
        normalized = _normalize_frame(self.data, contract=self.contract, context=self.context)
        object.__setattr__(self, "data", normalized)

    @classmethod
    def from_pandas(
        cls,
        frame: pd.DataFrame,
        *,
        dataset: DatasetName,
        context: FeatureContext | None = None,
    ) -> FeatureFrame:
        resolved_context = context or FeatureContext.from_frame(frame, dataset=dataset)
        return cls(data=frame, contract=get_contract(dataset), context=resolved_context)

    @property
    def dataset(self) -> DatasetName:
        return self.contract.dataset

    @property
    def time_column(self) -> str:
        return self.contract.time_column

    @property
    def symbols(self) -> tuple[str, ...]:
        values = self.data[SYMBOL_COLUMN].dropna().astype(str).str.upper().unique().tolist()
        return tuple(values)

    @property
    def is_panel(self) -> bool:
        return len(self.symbols) > 1

    def require_columns(self, *columns: str) -> FeatureFrame:
        checks.require_columns(self.data, columns, dataset=self.dataset)
        return self

    def to_pandas(self, *, copy: bool = False) -> pd.DataFrame:
        return self.data.copy(deep=True) if copy else self.data

    def with_data(self, data: pd.DataFrame) -> FeatureFrame:
        return FeatureFrame(data=data, contract=self.contract, context=self.context)


def get_contract(dataset: DatasetName) -> FrameContract:
    checks.validate_dataset_name(dataset)
    return FrameContract(
        dataset=dataset,
        time_column=DATASET_TIME_COLUMN[dataset],
        required_columns=DATASET_REQUIRED_COLUMNS[dataset],
        optional_columns=DATASET_OPTIONAL_COLUMNS[dataset],
        sort_columns=DATASET_SORT_COLUMNS[dataset],
    )


def coerce_feature_frame(
    data: pd.DataFrame,
    *,
    dataset: DatasetName,
    context: FeatureContext | None = None,
) -> FeatureFrame:
    return FeatureFrame.from_pandas(data, dataset=dataset, context=context)


def _normalize_frame(frame: pd.DataFrame, *, contract: FrameContract, context: FeatureContext) -> pd.DataFrame:
    raw = checks.require_dataframe(frame)
    normalized = raw.copy(deep=True)
    original_attrs = dict(raw.attrs)

    if SYMBOL_COLUMN not in normalized.columns:
        if context.symbol is None:
            raise DataContractError("Frame is missing 'symbol' and context.symbol is not available")
        normalized.insert(0, SYMBOL_COLUMN, str(context.symbol).upper())

    normalized = checks.normalize_symbol_values(normalized)
    checks.validate_required_dataset_columns(normalized, dataset=contract.dataset)
    checks.require_non_empty_symbol_values(normalized)
    normalized = checks.normalize_time_column(normalized, dataset=contract.dataset)
    normalized = checks.sort_frame(normalized, dataset=contract.dataset)
    checks.require_unique_index_keys(normalized, dataset=contract.dataset)

    normalized.attrs.clear()
    normalized.attrs.update(original_attrs)
    normalized.attrs[QMYTH_ATTR_KEY] = {
        "contract": {
            "dataset": contract.dataset,
            "time_column": contract.time_column,
            "required_columns": contract.required_columns,
            "optional_columns": contract.optional_columns,
            "sort_columns": contract.sort_columns,
        },
        "context": context.as_dict(),
    }
    return normalized


def _optional_str(value: Any) -> str | None:
    return None if value in {None, ""} else str(value)


def _optional_int(value: Any) -> int | None:
    if value in {None, ""}:
        return None
    return int(value)
