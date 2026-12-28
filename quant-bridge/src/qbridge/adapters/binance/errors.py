from __future__ import annotations

from qbridge.core.errors import AdapterError, AuthenticationError, RateLimitError


class BinanceApiError(AdapterError):
    def __init__(self, *, status_code: int, code: int | None, message: str) -> None:
        super().__init__(f"Binance API error {status_code} code={code}: {message}")
        self.status_code = status_code
        self.code = code
        self.message = message


def raise_for_binance_error(*, status_code: int, code: int | None, message: str) -> None:
    if status_code in {401, 403} or code in {-2014, -2015}:
        raise AuthenticationError(message)
    if status_code == 429 or code in {-1003, -1015}:
        raise RateLimitError(message)
    raise BinanceApiError(status_code=status_code, code=code, message=message)
