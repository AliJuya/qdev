from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterable

import pandas as pd
import pyarrow.parquet as pq

from qabyss.config.datasets import resolve_dataset
from qabyss.core.request import DataRequest
from qabyss.exceptions import DataValidationError
from qabyss.provider.agg_trades import discover_local_agg_trade_months
from qabyss.provider.klines import discover_local_kline_months
from qabyss.utils.time import YearMonth

if TYPE_CHECKING:
    from qabyss.provider.abyss_api import AbyssAPI


@dataclass(frozen=True)
class MonthCoverage:
    year_month: str
    parquet_path: Path
    row_count: int
    time_min: int | None
    time_max: int | None


class CoverageAPI:
    def __init__(self, api: "AbyssAPI") -> None:
        self._api = api

    def summary(
        self,
        *,
        dataset: str,
        interval: str | None = None,
        symbols: str | Iterable[str] | None = None,
        universe: str | None = None,
        start: object | None = None,
        end: object | None = None,
    ) -> dict[str, Any]:
        resolved_symbols = _resolve_symbols(self._api, symbols=symbols, universe=universe)
        rows = self.matrix(
            dataset=dataset,
            interval=interval,
            symbols=resolved_symbols,
            start=start,
            end=end,
        )
        if rows.empty:
            return {
                "dataset": dataset,
                "interval": interval,
                "symbols_requested": len(resolved_symbols),
                "symbols_with_data": 0,
                "symbols_without_data": len(resolved_symbols),
                "total_months_present": 0,
                "total_rows": 0,
                "start": _normalize_utc_timestamp(start),
                "end": _normalize_utc_timestamp(end),
            }

        coverage_values = rows["coverage_ratio"].dropna()
        return {
            "dataset": dataset,
            "interval": interval,
            "symbols_requested": len(resolved_symbols),
            "symbols_with_data": int((rows["months_present_count"] > 0).sum()),
            "symbols_without_data": int((rows["months_present_count"] == 0).sum()),
            "total_months_present": int(rows["months_present_count"].sum()),
            "total_rows": int(rows["actual_rows"].sum()),
            "start": _normalize_utc_timestamp(start),
            "end": _normalize_utc_timestamp(end),
            "coverage_ratio_min": None if coverage_values.empty else float(coverage_values.min()),
            "coverage_ratio_mean": None if coverage_values.empty else float(coverage_values.mean()),
            "coverage_ratio_max": None if coverage_values.empty else float(coverage_values.max()),
            "complete_symbols": int(rows["is_complete"].fillna(False).sum()),
        }

    def symbol(
        self,
        symbol: str,
        *,
        dataset: str,
        interval: str | None = None,
        start: object | None = None,
        end: object | None = None,
    ) -> dict[str, Any]:
        spec = resolve_dataset(dataset)
        normalized_symbol = str(symbol).upper()
        month_entries = _discover_months(
            self._api,
            dataset=dataset,
            interval=interval,
            symbol=normalized_symbol,
            start=start,
            end=end,
        )
        month_details = [_read_month_coverage(path.parquet_path, year_month=path.year_month.to_key(), spec=spec) for path in month_entries]
        month_keys = [entry.year_month for entry in month_details]
        requested_start = _coerce_timestamp_ms(start)
        requested_end = _coerce_timestamp_ms(end)

        result: dict[str, Any] = {
            "symbol": normalized_symbol,
            "dataset": spec.name,
            "interval": interval,
            "time_column": spec.time_column,
            "months_present": month_keys,
            "months_present_count": len(month_keys),
            "missing_months": _missing_month_keys(month_keys, start=start, end=end),
            "total_rows": int(sum(entry.row_count for entry in month_details)),
            "first_month": month_keys[0] if month_keys else None,
            "last_month": month_keys[-1] if month_keys else None,
            "time_min": next((entry.time_min for entry in month_details if entry.time_min is not None), None),
            "time_max": next((entry.time_max for entry in reversed(month_details) if entry.time_max is not None), None),
            "start": _normalize_utc_timestamp(start),
            "end": _normalize_utc_timestamp(end),
        }

        if requested_start is None or requested_end is None:
            result.update(
                {
                    "expected_rows": None,
                    "actual_rows": result["total_rows"],
                    "duplicate_rows": None,
                    "off_grid_rows": None,
                    "missing_rows": None,
                    "coverage_ratio": None,
                    "is_complete": None,
                }
            )
            return result

        if spec.name != "klines":
            range_rows = _read_time_column(
                self._api,
                dataset=spec.name,
                symbol=normalized_symbol,
                interval=interval,
                time_column=spec.time_column,
                start=start,
                end=end,
            )
            result.update(
                {
                    "expected_rows": None,
                    "actual_rows": int(len(range_rows)),
                    "duplicate_rows": int(len(range_rows) - len(set(range_rows))),
                    "off_grid_rows": None,
                    "missing_rows": None,
                    "coverage_ratio": None,
                    "is_complete": None,
                }
            )
            return result

        interval_ms = _interval_to_ms(interval)
        time_values = _read_time_column(
            self._api,
            dataset=spec.name,
            symbol=normalized_symbol,
            interval=interval,
            time_column=spec.time_column,
            start=start,
            end=end,
        )
        expected_rows = _expected_fixed_interval_rows(requested_start, requested_end, interval_ms)
        unique_times = sorted(set(time_values))
        off_grid_rows = sum(1 for value in unique_times if value % interval_ms != 0)
        on_grid_times = [value for value in unique_times if value % interval_ms == 0]
        missing_rows = max(0, expected_rows - len(on_grid_times))
        duplicate_rows = max(0, len(time_values) - len(unique_times))
        coverage_ratio = None if expected_rows == 0 else len(on_grid_times) / expected_rows

        result.update(
            {
                "expected_rows": expected_rows,
                "actual_rows": int(len(time_values)),
                "duplicate_rows": duplicate_rows,
                "off_grid_rows": off_grid_rows,
                "missing_rows": missing_rows,
                "coverage_ratio": coverage_ratio,
                "is_complete": expected_rows == 0
                or (
                    duplicate_rows == 0
                    and off_grid_rows == 0
                    and missing_rows == 0
                    and len(on_grid_times) == expected_rows
                ),
            }
        )
        return result

    def matrix(
        self,
        *,
        dataset: str,
        interval: str | None = None,
        symbols: str | Iterable[str] | None = None,
        universe: str | None = None,
        start: object | None = None,
        end: object | None = None,
    ) -> pd.DataFrame:
        resolved_symbols = _resolve_symbols(self._api, symbols=symbols, universe=universe)
        rows = [
            self.symbol(
                symbol,
                dataset=dataset,
                interval=interval,
                start=start,
                end=end,
            )
            for symbol in resolved_symbols
        ]
        frame = pd.DataFrame(rows)
        if frame.empty:
            return frame
        return frame.sort_values("symbol").reset_index(drop=True)

    def missing_months(
        self,
        symbol: str,
        *,
        dataset: str,
        interval: str | None = None,
        start: object | None = None,
        end: object | None = None,
    ) -> list[str]:
        payload = self.symbol(
            symbol,
            dataset=dataset,
            interval=interval,
            start=start,
            end=end,
        )
        value = payload.get("missing_months", [])
        return [str(item) for item in value]

    def assert_complete(
        self,
        *,
        dataset: str,
        interval: str,
        symbols: str | Iterable[str] | None = None,
        universe: str | None = None,
        start,
        end,
        min_ratio: float = 1.0,
    ) -> pd.DataFrame:
        frame = self.matrix(
            dataset=dataset,
            interval=interval,
            symbols=symbols,
            universe=universe,
            start=start,
            end=end,
        )
        if frame.empty:
            return frame

        invalid = frame[
            frame["coverage_ratio"].isna()
            | (frame["coverage_ratio"] < float(min_ratio))
            | (~frame["is_complete"].fillna(False))
        ].copy()
        if invalid.empty:
            return frame

        preview = ", ".join(
            f"{row.symbol}(ratio={row.coverage_ratio!r}, missing={row.missing_rows}, dup={row.duplicate_rows})"
            for row in invalid.head(5).itertuples(index=False)
        )
        raise DataValidationError(
            f"incomplete coverage for dataset='{dataset}' interval='{interval}' between "
            f"{_normalize_utc_timestamp(start)} and {_normalize_utc_timestamp(end)}: {preview}"
        )


def _resolve_symbols(api: "AbyssAPI", *, symbols: str | Iterable[str] | None, universe: str | None) -> list[str]:
    if symbols is not None and universe is not None:
        raise ValueError("provide either symbols or universe, not both")
    if universe is not None:
        return api.symbols_in_universe(universe)
    request = DataRequest.from_inputs(dataset="klines", symbols=symbols if symbols is not None else api.list_symbols(), interval="1m")
    return list(request.symbols)


def _discover_months(
    api: "AbyssAPI",
    *,
    dataset: str,
    interval: str | None,
    symbol: str,
    start: object | None,
    end: object | None,
):
    start_ms = _coerce_timestamp_ms(start)
    end_ms = _coerce_timestamp_ms(end)
    if dataset == "klines":
        return discover_local_kline_months(
            root=api.data_root,
            symbol=symbol,
            interval=interval or "",
            exchange=api.exchange,
            market=api.market,
            start_ms=start_ms,
            end_ms=end_ms,
        )
    if dataset == "agg_trades":
        return discover_local_agg_trade_months(
            root=api.data_root,
            symbol=symbol,
            exchange=api.exchange,
            market=api.market,
            start_ms=start_ms,
            end_ms=end_ms,
        )
    raise ValueError(f"coverage is not implemented for dataset '{dataset}'")


def _read_month_coverage(parquet_path: Path, *, year_month: str, spec) -> MonthCoverage:
    metadata = pq.read_metadata(parquet_path)
    schema_meta = metadata.schema.to_arrow_schema().metadata or {}
    time_min = _metadata_int(schema_meta, f"qabyss.time_min")
    time_max = _metadata_int(schema_meta, f"qabyss.time_max")
    if time_min is None:
        time_min = _metadata_int(schema_meta, f"qabyss.{spec.time_column}_min")
    if time_max is None:
        time_max = _metadata_int(schema_meta, f"qabyss.{spec.time_column}_max")
    return MonthCoverage(
        year_month=year_month,
        parquet_path=parquet_path,
        row_count=metadata.num_rows,
        time_min=time_min,
        time_max=time_max,
    )


def _metadata_int(metadata: dict[bytes, bytes], key: str) -> int | None:
    raw = metadata.get(key.encode("utf-8"))
    if raw is None:
        return None
    return int(raw.decode("utf-8"))


def _read_time_column(
    api: "AbyssAPI",
    *,
    dataset: str,
    symbol: str,
    interval: str | None,
    time_column: str,
    start: object | None,
    end: object | None,
) -> list[int]:
    frame = api.read(
        dataset=dataset,
        symbols=symbol,
        interval=interval,
        start=start,
        end=end,
        columns=[time_column],
        output="pandas",
        timestamp_mode="ms",
        numeric_mode="scaled_int",
        include_symbol_column=False,
    )
    if frame.empty:
        return []
    return [int(value) for value in frame[time_column].tolist()]


def _missing_month_keys(months_present: list[str], *, start: object | None, end: object | None) -> list[str]:
    if not months_present and start is None and end is None:
        return []
    if start is None:
        first = YearMonth.from_string(months_present[0]) if months_present else None
    else:
        first = _timestamp_to_year_month(start)
    if end is None:
        last = YearMonth.from_string(months_present[-1]) if months_present else None
    else:
        last = _timestamp_to_year_month(_end_minus_one_ms(end))
    if first is None or last is None:
        return []
    present = set(months_present)
    missing: list[str] = []
    current = first
    while current <= last:
        key = current.to_key()
        if key not in present:
            missing.append(key)
        current = current.next_month()
    return missing


def _expected_fixed_interval_rows(start_ms: int, end_ms: int, interval_ms: int) -> int:
    if end_ms <= start_ms:
        return 0
    first = ((start_ms + interval_ms - 1) // interval_ms) * interval_ms
    if first >= end_ms:
        return 0
    return ((end_ms - 1 - first) // interval_ms) + 1


def _interval_to_ms(interval: str | None) -> int:
    if interval is None:
        raise ValueError("interval is required for fixed-interval coverage checks")
    if interval.endswith("mo"):
        raise ValueError("calendar-month intervals are not supported for exact coverage assertions")
    unit = interval[-1]
    value = int(interval[:-1])
    if unit == "s":
        return value * 1_000
    if unit == "m":
        return value * 60_000
    if unit == "h":
        return value * 3_600_000
    if unit == "d":
        return value * 86_400_000
    if unit == "w":
        return value * 7 * 86_400_000
    raise ValueError(f"unsupported interval for coverage checks: {interval}")


def _coerce_timestamp_ms(value: object | None) -> int | None:
    if value is None:
        return None
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    else:
        timestamp = timestamp.tz_convert("UTC")
    return int(timestamp.value // 1_000_000)


def _normalize_utc_timestamp(value: object | None) -> str | None:
    if value is None:
        return None
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    else:
        timestamp = timestamp.tz_convert("UTC")
    return timestamp.isoformat()


def _timestamp_to_year_month(value: object) -> YearMonth:
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    else:
        timestamp = timestamp.tz_convert("UTC")
    return YearMonth(timestamp.year, timestamp.month)


def _end_minus_one_ms(value: object) -> dt.datetime:
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    else:
        timestamp = timestamp.tz_convert("UTC")
    return (timestamp - pd.Timedelta(milliseconds=1)).to_pydatetime()
