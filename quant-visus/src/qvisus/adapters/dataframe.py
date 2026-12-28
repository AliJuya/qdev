from qvisus.core.errors import AdapterError


class DataFrameAdapter:
    def not_implemented(self) -> None:
        raise AdapterError("DataFrame adapter is optional and deferred in the first slice.")
