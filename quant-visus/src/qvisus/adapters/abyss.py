from qvisus.core.errors import AdapterError


class QuantAbyssAdapter:
    def not_implemented(self) -> None:
        raise AdapterError("QuantAbyss adapter is planned but not implemented in the first slice.")

