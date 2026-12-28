from qvisus.core.errors import LiveRuntimeNotReadyError


class PollingLoop:
    def start(self, *args, **kwargs):
        raise LiveRuntimeNotReadyError("Polling runtime is deferred.")

