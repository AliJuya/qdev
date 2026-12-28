from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Mapping

from qvisus.core.invariants import sanitize_metadata


@dataclass(frozen=True, slots=True)
class RunManifest:
    run_id: str
    app_name: str | None
    mode: str | None
    data_path: str | None
    config_digest: str | None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))


@dataclass(frozen=True, slots=True)
class BacktestSummary:
    starting_equity: Decimal
    ending_equity: Decimal
    pnl: Decimal
    trade_count: int
    win_count: int | None = None
    loss_count: int | None = None
    winrate: Decimal | None = None
    max_drawdown: Decimal | None = None
    drawdown_pct: Decimal | None = None
    fees_paid: Decimal | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))


@dataclass(frozen=True, slots=True)
class RunArtifactSet:
    manifest: RunManifest
    summary: BacktestSummary | None
    equity_curve: tuple[tuple[str, Decimal, Decimal], ...]
    trades: tuple[object, ...]
    fills: tuple[object, ...]
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "equity_curve", tuple(self.equity_curve))
        object.__setattr__(self, "trades", tuple(self.trades))
        object.__setattr__(self, "fills", tuple(self.fills))
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))

