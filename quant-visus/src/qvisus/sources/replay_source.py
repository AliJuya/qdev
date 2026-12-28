from qvisus.core.errors import ConfigError


class ReplaySource:
    def not_implemented(self) -> None:
        raise ConfigError("ReplaySource is planned for deterministic live-dashboard replay and is deferred.")

