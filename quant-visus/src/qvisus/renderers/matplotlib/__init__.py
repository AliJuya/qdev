from qvisus.core.errors import RenderError


class MatplotlibRenderer:
    def render(self, *args, **kwargs):
        raise RenderError("MatplotlibRenderer is planned for static image export and deferred in the first slice.")

