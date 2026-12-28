from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass
from pathlib import Path


_MANIFEST_APPEND_LOCK = threading.Lock()


@dataclass(frozen=True)
class MonthlyArchiveManifestEntry:
    exchange: str
    market: str
    symbol: str
    dataset: str
    source_dataset: str
    interval: str | None
    year: int
    month: int
    source_url: str
    checksum_url: str
    raw_zip_path: str
    checksum_path: str
    extracted_csv_path: str | None
    expected_sha256: str
    actual_sha256: str
    size_bytes: int
    downloaded_at_utc: str
    last_modified: str | None
    checksum_verified: bool

    def to_json(self) -> str:
        return json.dumps(asdict(self), separators=(",", ":"), sort_keys=True)


def append_manifest_entry(path: Path, entry: MonthlyArchiveManifestEntry) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with _MANIFEST_APPEND_LOCK:
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(entry.to_json())
            handle.write("\n")


def read_manifest(path: Path) -> list[MonthlyArchiveManifestEntry]:
    if not path.exists():
        return []
    entries: list[MonthlyArchiveManifestEntry] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            payload = json.loads(line)
            entries.append(MonthlyArchiveManifestEntry(**payload))
    return entries
