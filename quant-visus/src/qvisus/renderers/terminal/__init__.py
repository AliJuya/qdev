from qvisus.core.errors import RenderError


class TerminalRenderer:
    def render(self, *args, **kwargs):
        raise RenderError("TerminalRenderer is planned for lightweight CLI monitoring and is deferred.")

