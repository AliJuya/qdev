from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class YearMonth:
    year: int
    month: int

    def __post_init__(self) -> None:
        if self.year < 2000:
            raise ValueError("year must be >= 2000")
        if self.month < 1 or self.month > 12:
            raise ValueError("month must be between 1 and 12")

    @classmethod
    def from_string(cls, value: str) -> "YearMonth":
        year_text, month_text = value.split("-", maxsplit=1)
        return cls(int(year_text), int(month_text))

    def to_key(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"

    def next_month(self) -> "YearMonth":
        if self.month == 12:
            return YearMonth(self.year + 1, 1)
        return YearMonth(self.year, self.month + 1)
