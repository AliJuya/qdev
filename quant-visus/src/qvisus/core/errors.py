class QVisusError(Exception):
    """Base error for QuantVisus."""


class ConfigError(QVisusError):
    """Raised when dashboard or source configuration is invalid."""


class ContractError(QVisusError):
    """Raised when upstream data cannot be normalized into a visual contract."""


class AdapterError(QVisusError):
    """Raised at upstream repository boundaries."""


class RenderError(QVisusError):
    """Raised when a renderer cannot consume a dashboard spec."""


class LiveRuntimeNotReadyError(QVisusError):
    """Raised for scaffolded live surfaces that are not production-ready yet."""

