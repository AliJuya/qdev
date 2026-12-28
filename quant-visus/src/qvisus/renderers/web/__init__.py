from qvisus.core.errors import RenderError


class WebRenderer:
    def render(self, *args, **kwargs):
        raise RenderError("WebRenderer is reserved for the live dashboard runtime and is not finalized yet.")

