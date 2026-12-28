from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import asyncio
import json
from pathlib import Path
import threading
import time
from typing import Any
import webbrowser

from qvisus.core.errors import LiveRuntimeNotReadyError
from qvisus.live.bridge_loader import build_bridge_from_profile
from qvisus.live.page import build_live_dashboard_page
from qvisus.live.serialization import serialize_live_state
from qvisus.live.bridge_runtime import BridgeLiveRuntime


@dataclass(slots=True)
class _LivePayloadHub:
    payload: dict[str, Any]
    version: int = 0
    condition: threading.Condition = field(default_factory=threading.Condition)

    def publish(self, payload: dict[str, Any]) -> None:
        with self.condition:
            self.payload = deepcopy(payload)
            self.version += 1
            self.condition.notify_all()

    def snapshot(self) -> tuple[int, dict[str, Any]]:
        with self.condition:
            return self.version, deepcopy(self.payload)

    def wait_for_update(self, last_version: int, timeout: float) -> tuple[int, dict[str, Any], bool]:
        with self.condition:
            changed = self.condition.wait_for(lambda: self.version != last_version, timeout=timeout)
            return self.version, deepcopy(self.payload), changed


@dataclass(slots=True)
class LiveServer:
    profile: str
    bridge: Any | None = None
    host: str = "127.0.0.1"
    port: int = 8765
    poll_interval: float = 2.0
    auto_open_browser: bool = True
    page_path: str = "/"
    _runtime: BridgeLiveRuntime = field(init=False)
    _hub: _LivePayloadHub = field(init=False)
    _http_server: ThreadingHTTPServer | None = field(init=False, default=None)
    _http_thread: threading.Thread | None = field(init=False, default=None)
    _poll_thread: threading.Thread | None = field(init=False, default=None)
    _stop_event: threading.Event = field(init=False, default_factory=threading.Event)

    def __post_init__(self) -> None:
        self._runtime = BridgeLiveRuntime(profile=self.profile)
        self._hub = _LivePayloadHub(
            payload={
                "generated_at": "",
                "error": None,
                "profile": {
                    "profile_id": self.profile,
                    "venue": "-",
                    "account_id": "-",
                    "account_type": "-",
                    "connected": False,
                    "last_heartbeat_ts": None,
                    "capabilities": {},
                },
                "health": {"connected": False, "event_stream_lag_ms": None, "last_reconciliation_ts": None, "warnings": []},
                "summary": {
                    "equity": "-",
                    "cash": "-",
                    "available_balance": "-",
                    "margin_used": "-",
                    "unrealized_pnl": "-",
                    "realized_pnl": "-",
                    "open_positions": 0,
                    "open_orders": 0,
                    "last_update_ts": "-",
                },
                "positions": [],
                "exposures": [],
            }
        )

    @property
    def url(self) -> str:
        host = "127.0.0.1" if self.host in {"0.0.0.0", "::"} else self.host
        return f"http://{host}:{self.bound_port}{self.page_path}"

    @property
    def bound_port(self) -> int:
        if self._http_server is None:
            return self.port
        return int(self._http_server.server_address[1])

    def start(self) -> "LiveServer":
        if self._http_server is not None:
            return self
        if self.bridge is None:
            self.bridge = build_bridge_from_profile(self.profile)
        self._runtime.attach_bridge(self.bridge)

        live_server = self

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path in {"/", "/index.html"}:
                    self._write_html(build_live_dashboard_page(profile=live_server.profile))
                    return
                if self.path == "/api/state":
                    _, payload = live_server._hub.snapshot()
                    self._write_json(payload)
                    return
                if self.path == "/api/stream":
                    self._stream_payloads()
                    return
                if self.path == "/health":
                    self._write_json({"ok": True, "profile": live_server.profile})
                    return
                self.send_error(HTTPStatus.NOT_FOUND)

            def log_message(self, format: str, *args: object) -> None:
                return

            def _write_html(self, payload: str) -> None:
                encoded = payload.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

            def _write_json(self, payload: dict[str, Any]) -> None:
                encoded = json.dumps(payload).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

            def _stream_payloads(self) -> None:
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                version, payload = live_server._hub.snapshot()
                try:
                    self.wfile.write(f"data: {json.dumps(payload)}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    while not live_server._stop_event.is_set():
                        version, payload, changed = live_server._hub.wait_for_update(version, timeout=15.0)
                        frame = f"data: {json.dumps(payload)}\n\n" if changed else ": keepalive\n\n"
                        self.wfile.write(frame.encode("utf-8"))
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    return

        self._http_server = ThreadingHTTPServer((self.host, self.port), _Handler)
        self._http_thread = threading.Thread(target=self._http_server.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True)
        self._poll_thread = threading.Thread(target=self._run_poller_thread, daemon=True)
        self._http_thread.start()
        self._poll_thread.start()
        if self.auto_open_browser:
            threading.Timer(0.6, lambda: webbrowser.open(self.url, new=2)).start()
        return self

    def serve(self) -> None:
        self.start()
        print(f"QuantVisus live dashboard serving at {self.url}")
        try:
            while self._http_thread is not None and self._http_thread.is_alive():
                self._http_thread.join(timeout=0.5)
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()

    def stop(self) -> None:
        self._stop_event.set()
        if self._http_server is not None:
            self._http_server.shutdown()
            self._http_server.server_close()
        if self._http_thread is not None:
            self._http_thread.join(timeout=3.0)
        if self._poll_thread is not None:
            self._poll_thread.join(timeout=5.0)
        self._http_server = None
        self._http_thread = None
        self._poll_thread = None

    def _run_poller_thread(self) -> None:
        asyncio.run(self._poll_forever())

    async def _poll_forever(self) -> None:
        if self.bridge is None:
            raise LiveRuntimeNotReadyError("LiveServer requires a QuantBridge instance before polling starts.")
        connected = False
        try:
            while not self._stop_event.is_set():
                try:
                    if not connected:
                        await self.bridge.connect()
                        connected = True
                    state = await self._runtime.refresh_snapshot()
                    self._hub.publish(serialize_live_state(state, profile_id=self.profile, error=None))
                except Exception as exc:
                    connected = False
                    state = self._runtime.state
                    self._hub.publish(serialize_live_state(state, profile_id=self.profile, error=str(exc)))
                await self._sleep_until_next_poll()
        finally:
            if connected:
                try:
                    await self.bridge.disconnect()
                except Exception:
                    pass

    async def _sleep_until_next_poll(self) -> None:
        remaining = max(0.1, self.poll_interval)
        while remaining > 0 and not self._stop_event.is_set():
            chunk = min(0.25, remaining)
            await asyncio.sleep(chunk)
            remaining -= chunk
