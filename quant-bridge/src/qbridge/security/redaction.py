from __future__ import annotations

from collections.abc import Mapping


def redact_mapping(mapping: Mapping[str, object], *, replacement: str = "***") -> dict[str, object]:
    redacted: dict[str, object] = {}
    for key, value in mapping.items():
        if any(token in key.lower() for token in ("secret", "token", "key", "passphrase")):
            redacted[key] = replacement
        elif isinstance(value, Mapping):
            redacted[key] = redact_mapping(value, replacement=replacement)
        else:
            redacted[key] = value
    return redacted
