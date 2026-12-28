from qvisus.core.errors import AdapterError


class QuantMythAdapter:
    def not_implemented(self) -> None:
        raise AdapterError("QuantMyth adapter is planned but not implemented in the first slice.")

