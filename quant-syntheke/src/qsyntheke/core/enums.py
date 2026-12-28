from __future__ import annotations

from enum import Enum


class Side(str, Enum):
    BUY = "buy"
    SELL = "sell"


class PositionSide(str, Enum):
    LONG = "long"
    SHORT = "short"
    FLAT = "flat"


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"
    STOP_LIMIT = "stop_limit"
    TAKE_PROFIT = "take_profit"


class OrderStatus(str, Enum):
    SUBMITTED = "submitted"
    OPEN = "open"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    EXPIRED = "expired"


class FillLiquidity(str, Enum):
    MAKER = "maker"
    TAKER = "taker"
    UNKNOWN = "unknown"


class EventSource(str, Enum):
    RESEARCH = "research"
    STRATEGY = "strategy"
    BACKTEST = "backtest"
    PAPER = "paper"
    LIVE = "live"
    MANUAL = "manual"


class RiskStatus(str, Enum):
    APPROVED = "approved"
    REJECTED = "rejected"
    SKIPPED = "skipped"


class RunStatus(str, Enum):
    INITIALIZED = "initialized"
    RUNNING = "running"
    REPORTED = "reported"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ArtifactFormat(str, Enum):
    JSON = "json"
    JSONL = "jsonl"
    PARQUET = "parquet"
    CSV = "csv"
    MARKDOWN = "markdown"
    PNG = "png"
    HTML = "html"

