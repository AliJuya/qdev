from qvisus.core.errors import ConfigError


def resample_not_implemented() -> None:
    raise ConfigError("Candle resampling is intentionally deferred in the first QuantVisus slice.")

