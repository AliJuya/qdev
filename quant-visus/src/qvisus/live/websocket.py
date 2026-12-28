from qvisus.core.errors import LiveRuntimeNotReadyError


class WebSocketHub:
    def start(self, *args, **kwargs):
        raise LiveRuntimeNotReadyError("Websocket runtime is scaffolded but not implemented in the first slice.")

