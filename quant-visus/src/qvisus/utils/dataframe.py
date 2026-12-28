from qvisus.core.errors import ConfigError


def dataframe_not_available() -> None:
    raise ConfigError("DataFrame-backed adapters are intentionally optional in the first QuantVisus slice.")

