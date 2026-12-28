from __future__ import annotations

import csv
from pathlib import Path

from qabyss.schemas import get_schema


def parse_csv_file(path: Path, dataset: str, expect_header: bool | None = None) -> list[dict[str, object]]:
    schema = get_schema(dataset)
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        return schema.parse_rows(reader, expect_header=expect_header)
