from __future__ import annotations

from pathlib import Path

from qabyss.exceptions import ChecksumMismatch
from qabyss.utils.hashing import sha256_file


def verify_sha256(path: Path, expected_sha256: str) -> str:
    actual_sha256 = sha256_file(path)
    if actual_sha256 != expected_sha256:
        raise ChecksumMismatch(f"checksum mismatch for {path}: expected {expected_sha256}, got {actual_sha256}")
    return actual_sha256
