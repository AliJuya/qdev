from qvisus.core.errors import LiveRuntimeNotReadyError


class EventStream:
    def start(self, *args, **kwargs):
        raise LiveRuntimeNotReadyError("Event streaming runtime is deferred.")

