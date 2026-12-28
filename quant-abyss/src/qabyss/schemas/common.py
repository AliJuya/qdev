from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Callable, Iterable, Sequence

from qabyss.exceptions import DataValidationError


Parser = Callable[[str], object]


def parse_int(value: str) -> int:
    return int(value)


def parse_decimal(value: str) -> Decimal:
    return Decimal(value)


def parse_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise ValueError(f"unsupported boolean value: {value!r}")


@dataclass(frozen=True)
class ColumnSpec:
    name: str
    parser: Parser


@dataclass(frozen=True)
class DatasetSchema:
    dataset: str
    header: tuple[str, ...]
    columns: tuple[ColumnSpec, ...]

    def validate_header(self, row: Sequence[str]) -> None:
        received = tuple(row)
        if received != self.header:
            raise DataValidationError(
                f"header mismatch for {self.dataset}: expected {self.header}, received {received}"
            )

    def parse_row(self, row: Sequence[str]) -> dict[str, object]:
        if len(row) != len(self.columns):
            raise DataValidationError(
                f"row length mismatch for {self.dataset}: expected {len(self.columns)}, received {len(row)}"
            )
        parsed: dict[str, object] = {}
        for spec, raw_value in zip(self.columns, row, strict=True):
            try:
                parsed[spec.name] = spec.parser(raw_value)
            except Exception as exc:
                raise DataValidationError(
                    f"failed to parse column '{spec.name}' in dataset '{self.dataset}' with value {raw_value!r}"
                ) from exc
        return parsed

    def parse_rows(self, rows: Iterable[Sequence[str]], expect_header: bool | None = True) -> list[dict[str, object]]:
        iterator = iter(rows)
        try:
            first_row = next(iterator)
        except StopIteration as exc:
            raise DataValidationError(f"empty csv for dataset '{self.dataset}'") from exc

        if expect_header is True:
            self.validate_header(first_row)
            return [self.parse_row(row) for row in iterator]

        if expect_header is None and tuple(first_row) == self.header:
            return [self.parse_row(row) for row in iterator]

        return [self.parse_row(first_row), *[self.parse_row(row) for row in iterator]]
