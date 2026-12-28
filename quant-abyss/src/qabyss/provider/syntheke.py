from __future__ import annotations

from typing import Any

import pandas as pd


_KLINE_COLUMNS: tuple[str, ...] = (
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "close_time",
    "quote_volume",
    "count",
)


def required_kline_columns() -> tuple[str, ...]:
    return _KLINE_COLUMNS


def frame_to_kline_contracts(
    frame: pd.DataFrame,
    *,
    exchange: str,
    market: str,
    interval: str,
    default_symbol: str | None = None,
) -> tuple[Any, ...]:
    from qsyntheke import Kline

    contracts: list[Kline] = []
    for row in frame.itertuples(index=False):
        payload = row._asdict()
        symbol = payload.get("symbol") or default_symbol
        if symbol is None:
            raise ValueError("symbol is required to build Kline contracts")
        contracts.append(
            Kline(
                symbol=symbol,
                exchange=exchange,
                market=market,
                interval=interval,
                open_time=payload["open_time"],
                close_time=payload["close_time"],
                open=float(payload["open"]),
                high=float(payload["high"]),
                low=float(payload["low"]),
                close=float(payload["close"]),
                volume=float(payload.get("volume", 0.0)),
                quote_volume=float(payload.get("quote_volume", 0.0)),
                trade_count=int(payload.get("count", 0)),
            )
        )
    return tuple(contracts)


def symbol_metadata_to_contract(metadata: dict[str, object], *, exchange: str, market: str):
    from qsyntheke import SymbolMetadataSnapshot

    return SymbolMetadataSnapshot(
        symbol=metadata.get("symbol"),
        exchange=exchange,
        market=market,
        as_of_time=_metadata_as_of_time(metadata),
        exchange_status=metadata.get("current_status") or "UNKNOWN",
        underlying_type=_string_or_none(metadata.get("underlyingType")),
        base_asset=_string_or_none(metadata.get("baseAsset")),
        quote_asset=_string_or_none(metadata.get("quoteAsset")),
        onboard_time=_epoch_ms_to_iso(metadata.get("onboardDate")),
        extra_metadata={
            "contractType": _string_or_none(metadata.get("contractType")) or "",
            "marginAsset": _string_or_none(metadata.get("marginAsset")) or "",
            "metadata_as_of_date": _string_or_none(metadata.get("metadata_as_of_date")) or "",
        },
    )


def universe_memberships_to_contracts(metadata: dict[str, object], *, as_of_time: object):
    from qsyntheke import UniverseMembership

    symbol = metadata.get("symbol")
    memberships = metadata.get("universe_memberships", [])
    if not isinstance(memberships, list):
        return ()
    return tuple(
        UniverseMembership(
            universe_name=str(name),
            symbol=symbol,
            as_of_time=as_of_time,
            is_active=True,
        )
        for name in memberships
        if str(name).strip()
    )


def _metadata_as_of_time(metadata: dict[str, object]) -> str:
    for key in ("metadata_last_updated_at_utc", "data_state_last_updated_at_utc"):
        value = metadata.get(key)
        if value:
            return str(value)
    value = metadata.get("metadata_as_of_date")
    if value:
        return f"{value}T00:00:00Z"
    return "1970-01-01T00:00:00Z"


def _epoch_ms_to_iso(value: object) -> str | None:
    if value is None:
        return None
    try:
        timestamp = pd.to_datetime(int(value), unit="ms", utc=True)
    except (TypeError, ValueError):
        return None
    return timestamp.isoformat().replace("+00:00", "Z")


def _string_or_none(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
