from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import ModuleType
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from qbridge.adapters.binance.errors import raise_for_binance_error
from qbridge.core.time import to_unix_ms
from qbridge.security.credentials import ResolvedCredentials


@dataclass(frozen=True, slots=True)
class BinanceHttpResponse:
    status_code: int
    payload: dict[str, Any] | list[dict[str, Any]]
    headers: dict[str, str]


class BinanceFuturesRestClient:
    def __init__(
        self,
        *,
        credentials: ResolvedCredentials,
        base_url: str = "https://fapi.binance.com",
        recv_window_ms: int = 5000,
        timeout_seconds: float = 15.0,
    ) -> None:
        self.credentials = credentials
        self.base_url = base_url.rstrip("/")
        self.recv_window_ms = recv_window_ms
        self.timeout_seconds = timeout_seconds

    @classmethod
    def from_python_secrets_file(
        cls,
        path: str | Path,
        *,
        base_url: str = "https://fapi.binance.com",
        recv_window_ms: int = 5000,
        timeout_seconds: float = 15.0,
    ) -> "BinanceFuturesRestClient":
        module = _load_module(path)
        api_key = getattr(module, "binance_api_key")
        api_secret = getattr(module, "binance_secret_key")
        credentials = ResolvedCredentials(
            credential_id=str(path),
            api_key=api_key,
            api_secret=api_secret,
        )
        return cls(
            credentials=credentials,
            base_url=base_url,
            recv_window_ms=recv_window_ms,
            timeout_seconds=timeout_seconds,
        )

    def get_exchange_info(self) -> dict[str, Any]:
        return self._request_json("GET", "/fapi/v1/exchangeInfo")

    def get_price_ticker(self, symbol: str) -> dict[str, Any]:
        return self._request_json("GET", "/fapi/v1/ticker/price", params={"symbol": symbol})

    def get_mark_price(self, symbol: str) -> dict[str, Any]:
        return self._request_json("GET", "/fapi/v1/premiumIndex", params={"symbol": symbol})

    def get_balance(self) -> list[dict[str, Any]]:
        try:
            return self._request_json("GET", "/fapi/v3/balance", signed=True)
        except Exception:
            return self._request_json("GET", "/fapi/v2/balance", signed=True)

    def get_account_info(self) -> dict[str, Any]:
        try:
            return self._request_json("GET", "/fapi/v3/account", signed=True)
        except Exception:
            return self._request_json("GET", "/fapi/v2/account", signed=True)

    def get_position_mode(self) -> dict[str, Any]:
        return self._request_json("GET", "/fapi/v1/positionSide/dual", signed=True)

    def get_position_risk(self, symbol: str | None = None) -> list[dict[str, Any]]:
        params = None if symbol is None else {"symbol": symbol}
        try:
            return self._request_json("GET", "/fapi/v3/positionRisk", params=params, signed=True)
        except Exception:
            return self._request_json("GET", "/fapi/v2/positionRisk", params=params, signed=True)

    def get_open_orders(self, symbol: str | None = None) -> list[dict[str, Any]]:
        params = None if symbol is None else {"symbol": symbol}
        return self._request_json("GET", "/fapi/v1/openOrders", params=params, signed=True)

    def get_all_orders(
        self,
        *,
        symbol: str,
        order_id: int | None = None,
        start_time_ms: int | None = None,
        end_time_ms: int | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"symbol": symbol}
        if order_id is not None:
            params["orderId"] = order_id
        if start_time_ms is not None:
            params["startTime"] = start_time_ms
        if end_time_ms is not None:
            params["endTime"] = end_time_ms
        if limit is not None:
            params["limit"] = limit
        return self._request_json("GET", "/fapi/v1/allOrders", params=params, signed=True)

    def get_order(self, *, symbol: str, order_id: int | None = None, orig_client_order_id: str | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {"symbol": symbol}
        if order_id is not None:
            params["orderId"] = order_id
        if orig_client_order_id is not None:
            params["origClientOrderId"] = orig_client_order_id
        return self._request_json("GET", "/fapi/v1/order", params=params, signed=True)

    def place_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request_json("POST", "/fapi/v1/order", params=payload, signed=True)

    def place_algo_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request_json("POST", "/fapi/v1/algoOrder", params=payload, signed=True)

    def modify_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request_json("PUT", "/fapi/v1/order", params=payload, signed=True)

    def cancel_order(self, *, symbol: str, order_id: int | None = None, orig_client_order_id: str | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {"symbol": symbol}
        if order_id is not None:
            params["orderId"] = order_id
        if orig_client_order_id is not None:
            params["origClientOrderId"] = orig_client_order_id
        return self._request_json("DELETE", "/fapi/v1/order", params=params, signed=True)

    def cancel_algo_order(self, *, algo_id: int | None = None, client_algo_id: str | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if algo_id is not None:
            params["algoId"] = algo_id
        if client_algo_id is not None:
            params["clientAlgoId"] = client_algo_id
        return self._request_json("DELETE", "/fapi/v1/algoOrder", params=params, signed=True)

    def cancel_all_open_orders(self, *, symbol: str) -> dict[str, Any]:
        return self._request_json("DELETE", "/fapi/v1/allOpenOrders", params={"symbol": symbol}, signed=True)

    def cancel_all_algo_open_orders(self, *, symbol: str) -> dict[str, Any]:
        return self._request_json("DELETE", "/fapi/v1/algoOpenOrders", params={"symbol": symbol}, signed=True)

    def change_initial_leverage(self, *, symbol: str, leverage: int) -> dict[str, Any]:
        return self._request_json("POST", "/fapi/v1/leverage", params={"symbol": symbol, "leverage": leverage}, signed=True)

    def get_open_algo_orders(self, *, symbol: str | None = None, algo_type: str = "CONDITIONAL") -> list[dict[str, Any]]:
        params: dict[str, Any] = {"algoType": algo_type}
        if symbol is not None:
            params["symbol"] = symbol
        return self._request_json("GET", "/fapi/v1/openAlgoOrders", params=params, signed=True)

    def get_all_algo_orders(
        self,
        *,
        symbol: str,
        algo_id: int | None = None,
        start_time_ms: int | None = None,
        end_time_ms: int | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"symbol": symbol}
        if algo_id is not None:
            params["algoId"] = algo_id
        if start_time_ms is not None:
            params["startTime"] = start_time_ms
        if end_time_ms is not None:
            params["endTime"] = end_time_ms
        if limit is not None:
            params["limit"] = limit
        return self._request_json("GET", "/fapi/v1/allAlgoOrders", params=params, signed=True)

    def get_user_trades(
        self,
        *,
        symbol: str,
        order_id: int | None = None,
        start_time_ms: int | None = None,
        end_time_ms: int | None = None,
        from_id: int | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"symbol": symbol}
        if order_id is not None:
            params["orderId"] = order_id
        if start_time_ms is not None:
            params["startTime"] = start_time_ms
        if end_time_ms is not None:
            params["endTime"] = end_time_ms
        if from_id is not None:
            params["fromId"] = from_id
        if limit is not None:
            params["limit"] = limit
        return self._request_json("GET", "/fapi/v1/userTrades", params=params, signed=True)

    def get_income_history(
        self,
        *,
        symbol: str | None = None,
        income_type: str | None = None,
        start_time_ms: int | None = None,
        end_time_ms: int | None = None,
        page: int | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}
        if symbol is not None:
            params["symbol"] = symbol
        if income_type is not None:
            params["incomeType"] = income_type
        if start_time_ms is not None:
            params["startTime"] = start_time_ms
        if end_time_ms is not None:
            params["endTime"] = end_time_ms
        if page is not None:
            params["page"] = page
        if limit is not None:
            params["limit"] = limit
        return self._request_json("GET", "/fapi/v1/income", params=params, signed=True)

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        signed: bool = False,
    ) -> Any:
        response = self._request(method, path, params=params, signed=signed)
        return response.payload

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        signed: bool = False,
    ) -> BinanceHttpResponse:
        normalized = _normalize_params(params or {})
        headers = {"X-MBX-APIKEY": self.credentials.api_key.get_secret_value()}
        if signed:
            normalized["recvWindow"] = str(self.recv_window_ms)
            normalized["timestamp"] = str(to_unix_ms(datetime.now(timezone.utc)))
            query_string = urlencode(list(normalized.items()))
            signature = hmac.new(
                self.credentials.api_secret.get_secret_value().encode("utf-8"),
                query_string.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            normalized["signature"] = signature

        query_string = urlencode(list(normalized.items()))
        url = f"{self.base_url}{path}"
        body: bytes | None = None
        if method in {"GET", "DELETE"}:
            if query_string:
                url = f"{url}?{query_string}"
        else:
            body = query_string.encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"

        request = Request(url, data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=self.timeout_seconds) as handle:
                raw = handle.read().decode("utf-8")
                payload = json.loads(raw) if raw else {}
                return BinanceHttpResponse(
                    status_code=handle.status,
                    payload=payload,
                    headers={key.lower(): value for key, value in handle.headers.items()},
                )
        except HTTPError as exc:
            raw = exc.read().decode("utf-8")
            payload = json.loads(raw) if raw else {}
            code = payload.get("code") if isinstance(payload, dict) else None
            message = payload.get("msg", raw) if isinstance(payload, dict) else raw
            raise_for_binance_error(status_code=exc.code, code=code, message=message)


def _normalize_params(params: dict[str, Any]) -> dict[str, str]:
    normalized: dict[str, str] = {}
    for key, value in params.items():
        if value is None:
            continue
        if isinstance(value, bool):
            normalized[key] = "true" if value else "false"
        elif isinstance(value, Decimal):
            normalized[key] = format(value, "f")
        else:
            normalized[key] = str(value)
    return normalized


def _load_module(path: str | Path) -> ModuleType:
    import importlib.util
    import sys

    file_path = Path(path)
    module_name = f"_qbridge_secrets_{file_path.stem}"
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"unable to load secret module from {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module
