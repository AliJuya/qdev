from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import is_dataclass
from types import MappingProxyType
from typing import Any

from qvisus.core.errors import ContractError


_RAW_PAYLOAD_KEYS = frozenset({
    "api_key",
    "secret",
    "listenKey",
    "signature",
    "raw_payload",
    "raw_response",
    "native_payload",
    "binance_payload",
    "lighter_payload",
    "bybit_payload",
})


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ContractError(message)


def freeze_value(value: Any) -> Any:
    if is_dataclass(value):
        return value
    if isinstance(value, Mapping):
        frozen = {str(key): freeze_value(item) for key, item in value.items()}
        return MappingProxyType(frozen)
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray, tuple)):
        return tuple(freeze_value(item) for item in value)
    if isinstance(value, tuple):
        return tuple(freeze_value(item) for item in value)
    return deepcopy(value)


def sanitize_metadata(metadata: Mapping[str, Any] | None) -> Mapping[str, Any]:
    metadata = metadata or {}
    assert_no_raw_payload_leakage(metadata)
    return freeze_value(metadata)


def assert_no_raw_payload_leakage(mapping: Mapping[str, Any]) -> None:
    stack = [mapping]
    while stack:
        current = stack.pop()
        for key, value in current.items():
            if str(key) in _RAW_PAYLOAD_KEYS:
                raise ContractError(f"raw broker payload leakage is forbidden: {key}")
            if isinstance(value, Mapping):
                stack.append(value)
