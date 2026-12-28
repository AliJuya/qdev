from __future__ import annotations

import hashlib
from pathlib import Path


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def parse_binance_checksum(text: str) -> tuple[str, str]:
    line = text.strip()
    if not line:
        raise ValueError("empty checksum content")
    parts = line.split()
    if len(parts) != 2:
        raise ValueError(f"unexpected checksum format: {text!r}")
    return parts[0], parts[1]
