from __future__ import annotations

from collections.abc import Mapping
from typing import Any


_REDACTED = {"api_key", "secret", "token", "signature", "listenKey", "password"}


def redact_mapping(payload: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in payload.items():
        if key in _REDACTED:
            out[key] = "***REDACTED***"
        elif isinstance(value, Mapping):
            out[key] = redact_mapping(value)
        else:
            out[key] = value
    return out

