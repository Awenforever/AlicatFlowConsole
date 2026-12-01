"""The window's half of the I/O split.

DaemonEngine looks like the in-process Engine to the rest of the app: the
worker keeps calling connect / poll_all / snapshot_list, and every call is
carried to alicatd, which owns the COM ports.  Nothing here touches a serial
port, so a freeze in the UI cannot strand the rig.
"""
from __future__ import annotations

import pickle
import socket
import struct
from typing import Any
import contextlib

DEFAULT_RPC_PORT = 8767
CONNECT_TIMEOUT_S = 3.0
CALL_TIMEOUT_S = 20.0
CONNECT_TIMEOUT_S_LONG = 240.0


class DaemonError(RuntimeError):
    """The daemon refused or could not answer a call."""


class DaemonEngine:
    """Engine-shaped proxy over alicatd's RPC channel."""

    def __init__(self, host: str = "127.0.0.1", port: int = DEFAULT_RPC_PORT,
                 read_only: bool = False):
        self.host = host
        self.port = port
        self._sock: socket.socket | None = None
        self._cache_snapshots: dict[str, Any] = {}
        self._connected = False
        self.read_only = read_only
        self.last_write_note = ""

    # ------------------------------------------------------------ transport
    def _ensure(self) -> socket.socket:
        if self._sock is None:
            sock = socket.create_connection((self.host, self.port),
                                            timeout=CONNECT_TIMEOUT_S)
            sock.settimeout(CALL_TIMEOUT_S)
            self._sock = sock
        return self._sock

    def close(self) -> None:
        if self._sock is not None:
            with contextlib.suppress(OSError):
                self._sock.close()
            self._sock = None

    def _call(self, method: str, *args, timeout: float = CALL_TIMEOUT_S,
              **kwargs) -> Any:
        payload = pickle.dumps({"method": method, "args": args,
                                "kwargs": kwargs}, protocol=4)
        sock = self._ensure()
        sock.settimeout(timeout)
        sock.sendall(struct.pack(">I", len(payload)) + payload)
        header = self._recv_exact(sock, 4)
        if not header:
            raise DaemonError("daemon closed the connection")
        size = struct.unpack(">I", header)[0]
        body = self._recv_exact(sock, size)
        if not body:
            raise DaemonError("daemon closed the connection")
        reply = pickle.loads(body)
        if not reply.get("ok"):
            raise DaemonError(reply.get("error") or "daemon call failed")
        return reply.get("result")

    @staticmethod
    def _recv_exact(sock: socket.socket, size: int) -> bytes:
        chunks = bytearray()
        while len(chunks) < size:
            part = sock.recv(size - len(chunks))
            if not part:
                return b""
            chunks.extend(part)
        return bytes(chunks)

    # --------------------------------------------------------------- engine
    #: A ping is a liveness question asked from the UI thread, so it may not
    #: inherit the 20 s call budget: a foreign process holding the port made the
    #: window freeze for that long while the footer decided its glyph state.
    PING_TIMEOUT_S = 0.6

    def ping(self, timeout: float = PING_TIMEOUT_S) -> bool:
        try:
            return bool(self._call("connected", timeout=timeout))
        except (OSError, DaemonError, TimeoutError):
            return False

    def connect(self, *args, **kwargs):
        result = self._call("connect", *args,
                            timeout=CONNECT_TIMEOUT_S_LONG, **kwargs)
        if not hasattr(result, "connected"):
            # The daemon can answer a second connect with a bare boolean; the
            # window only understands ConnectionResult, so normalise instead
            # of failing the whole worker.
            from .models import ConnectionResult

            ok = bool(result) if isinstance(result, bool) else True
            result = ConnectionResult(ok, "由 alicatd 接管" if ok else "连接失败",
                                      [], [])
        self._connected = bool(result.connected)
        return result

    def disconnect(self) -> None:
        try:
            self._call("disconnect")
        finally:
            self._connected = False

    def reconnect(self, *args, **kwargs):
        return self._call("reconnect", *args, **kwargs)

    def poll_all(self, *args, **kwargs):
        result = self._call("poll_all", *args, **kwargs)
        self._cache_snapshots = {
            snap.device_id: snap for snap in result} if result else {}
        return result

    def snapshot_list(self):
        if self._cache_snapshots:
            return list(self._cache_snapshots.values())
        result = self._call("snapshot_list")
        self._cache_snapshots = {snap.device_id: snap for snap in result}
        return result

    @property
    def snapshots(self) -> dict[str, Any]:
        return self._cache_snapshots

    @property
    def connected(self) -> bool:
        return self._connected

    @connected.setter
    def connected(self, value: bool) -> None:
        self._connected = bool(value)

    # ------------------------------------------------------- writes / config
    def apply_condition(self, *args, **kwargs):
        result = self._call("apply_condition", *args, **kwargs)
        self.last_write_note = (getattr(self, "last_write_note", "") or "")
        return result

    def manual_setpoint(self, *args, **kwargs):
        return self._call("manual_setpoint", *args, **kwargs)

    def shut_all(self, *args, **kwargs):
        return self._call("shut_all", *args, **kwargs)

    def change_gas(self, *args, **kwargs):
        return self._call("change_gas", *args, **kwargs)

    def change_units(self, *args, **kwargs):
        return self._call("change_units", *args, **kwargs)

    def tare_device(self, *args, **kwargs):
        return self._call("tare_device", *args, **kwargs)

    def scan(self, *args, **kwargs):
        return self._call("scan", *args, **kwargs)

    def set_read_only(self, value: bool) -> None:
        self.read_only = bool(value)
        self._call("set_read_only", bool(value))

    def __getattr__(self, name: str):
        # Anything else the window touches is forwarded lazily.
        if name.startswith("_"):
            raise AttributeError(name)

        def _proxy(*args, **kwargs):
            return self._call(name, *args, **kwargs)

        return _proxy
