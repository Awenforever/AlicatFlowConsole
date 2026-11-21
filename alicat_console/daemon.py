"""Headless I/O daemon: owns the serial bus so the UI cannot take it down.

The GUI never opens a COM port.  This process polls the devices, answers the
window over loopback and, if the window stops talking to it, brings the rig to
a safe state on its own: every setpoint to zero, then valves held closed.
That is the difference between "the window froze" and "the experiment ran
away".

Protocol: one JSON object per line, both directions.
    client -> daemon : {"cmd": "hello"} {"cmd": "state"} {"cmd": "zero_all"}
                       {"cmd": "hold_all"} {"cmd": "set", "device": "...",
                        "value": 12.5}
    daemon -> client : {"type": "hello"|"state"|"ack"|"error", ...}
"""
from __future__ import annotations

import argparse
import json
import logging
import socket
import threading
import time
from dataclasses import asdict
from typing import Any

from .config import load_config
from .engine import Engine

logger = logging.getLogger(__name__)

DEFAULT_PORT = 8766
CLIENT_TIMEOUT_S = 3.0
POLL_INTERVAL_S = 0.2


def _snapshot_dict(snap: Any) -> dict:
    """Small, stable view of a device reading (no data tables)."""
    return {
        "id": snap.device_id,
        "unit": snap.unit_id,
        "online": bool(snap.online),
        "setpoint": snap.setpoint,
        "mass_flow": snap.mass_flow,
        "volumetric_flow": snap.volumetric_flow,
        "pressure": snap.pressure,
        "temperature": snap.temperature,
        "gas": snap.gas,
        "status": list(snap.status or []),
        "error": snap.error,
        "latency_ms": snap.latency_ms,
        "total": snap.total,
    }


class IoDaemon:
    def __init__(self, cfg, bus, host: str = "127.0.0.1",
                 port: int = DEFAULT_PORT,
                 client_timeout_s: float = CLIENT_TIMEOUT_S,
                 poll_interval_s: float = POLL_INTERVAL_S,
                 read_only: bool = False):
        self.cfg = cfg
        self.bus = bus
        self.engine = Engine(cfg, bus, read_only=read_only)
        self.host = host
        self.port = port
        self.client_timeout_s = client_timeout_s
        self.poll_interval_s = poll_interval_s
        self.read_only = read_only

        self._lock = threading.Lock()
        self._client: socket.socket | None = None
        self._client_seen = 0.0
        self._last_state: dict[str, dict] = {}
        self._stop = threading.Event()
        self._safe_stopped = False
        self._server: socket.socket | None = None
        self._threads: list[threading.Thread] = []
        self.events: list[tuple[float, str]] = []

    # ------------------------------------------------------------- lifecycle
    def start(self) -> None:
        self.bus.connect()
        self._server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server.bind((self.host, self.port))
        self._server.listen(1)
        self.port = self._server.getsockname()[1]
        self._threads = [
            threading.Thread(target=self._serve, name="alicatd-accept",
                             daemon=True),
            threading.Thread(target=self._poll_loop, name="alicatd-poll",
                             daemon=True),
        ]
        for thread in self._threads:
            thread.start()

    def stop(self) -> None:
        self._stop.set()
        with self._lock:
            client = self._client
            self._client = None
        if client is not None:
            try:
                client.close()
            except OSError:
                pass
        if self._server is not None:
            try:
                self._server.close()
            except OSError:
                pass
        for thread in self._threads:
            thread.join(timeout=2.0)

    # ---------------------------------------------------------------- safety
    def safe_stop(self, reason: str) -> None:
        """Zero every setpoint, then hold the valves closed."""
        if self.read_only:
            self._note(f"safe stop skipped in read-only mode ({reason})")
            return
        for device in self.cfg.devices:
            if not device.enabled:
                continue
            try:
                self.bus.shut_device(device)
                self.bus.hold_closed(device)
            except Exception as exc:  # one dead device must not stop the rest
                self._note(f"{device.unit_id}: safe stop failed: {exc}")
                continue
        self._safe_stopped = True
        self._note(f"safe stop: {reason}")

    def resume(self) -> None:
        self._safe_stopped = False
        self._note("resumed by client")

    # ---------------------------------------------------------------- socket
    def _note(self, text: str) -> None:
        stamp = time.time()
        self.events.append((stamp, text))
        logger.info("%s", text)

    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = self._server.accept()
            except OSError:
                return
            self._attach(conn)

    def _attach(self, conn: socket.socket) -> None:
        with self._lock:
            old = self._client
            self._client = conn
            self._client_seen = time.monotonic()
        if old is not None:
            try:
                old.close()
            except OSError:
                pass
        threading.Thread(target=self._read_client, args=(conn,),
                         name="alicatd-client", daemon=True).start()
        self._send(conn, {"type": "hello", "port": self.port,
                          "devices": [d.unit_id for d in self.cfg.devices]})

    def _read_client(self, conn: socket.socket) -> None:
        buffer = b""
        while not self._stop.is_set():
            try:
                chunk = conn.recv(4096)
            except OSError:
                break
            if not chunk:
                break
            buffer += chunk
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                try:
                    message = json.loads(line.decode("utf-8", "replace"))
                except ValueError:
                    self._send(conn, {"type": "error", "message": "bad json"})
                    continue
                self._handle(conn, message)
        with self._lock:
            if self._client is conn:
                self._client = None

    def _send(self, conn: socket.socket, payload: dict) -> None:
        try:
            conn.sendall((json.dumps(payload, ensure_ascii=False) + "\n")
                         .encode("utf-8"))
        except OSError:
            pass

    def _handle(self, conn: socket.socket, message: dict) -> None:
        cmd = str(message.get("cmd", "")).lower()
        self._client_seen = time.monotonic()
        if cmd in ("hello", "ping"):
            self.resume()
            self._send(conn, {"type": "hello", "safe_stopped":
                              self._safe_stopped})
        elif cmd == "state":
            self._send(conn, {"type": "state",
                              "devices": list(self._last_state.values()),
                              "safe_stopped": self._safe_stopped})
        elif cmd == "zero_all":
            self.safe_stop("zero_all by client")
            self._send(conn, {"type": "ack", "cmd": cmd})
        elif cmd == "hold_all":
            for device in self.cfg.devices:
                if device.enabled:
                    try:
                        self.bus.hold_closed(device)
                    except Exception:
                        pass
            self._send(conn, {"type": "ack", "cmd": cmd})
        elif cmd == "set":
            device = self._device(message.get("device"))
            if device is None:
                self._send(conn, {"type": "error", "message": "unknown device"})
                return
            if self._safe_stopped:
                self._send(conn, {"type": "error",
                                  "message": "safe stop active; resume first"})
                return
            try:
                value = float(message.get("value"))
            except (TypeError, ValueError):
                self._send(conn, {"type": "error", "message": "bad value"})
                return
            try:
                frame = self.bus.set_setpoint(device, value)
            except Exception as exc:
                self._send(conn, {"type": "error", "message": str(exc)})
                return
            self._send(conn, {"type": "ack", "cmd": cmd,
                              "setpoint": frame.setpoint})
        elif cmd == "stop":
            self._send(conn, {"type": "ack", "cmd": cmd})
            self._stop.set()
        else:
            self._send(conn, {"type": "error", "message": "unknown command"})

    def _device(self, device_id: Any):
        for device in self.cfg.devices:
            if device.id == device_id:
                return device
        return None

    # ------------------------------------------------------------------ poll
    def _poll_loop(self) -> None:
        last_poll = 0.0
        while not self._stop.is_set():
            now = time.monotonic()
            if now - last_poll >= self.poll_interval_s:
                last_poll = now
                try:
                    self.engine.poll_all()
                    self._last_state = {
                        snap.device_id: _snapshot_dict(snap)
                        for snap in self.engine.snapshot_list()
                    }
                except Exception as exc:
                    self._note(f"poll failed: {exc}")
            self._watch_client()
            self._stop.wait(0.05)

    def _watch_client(self) -> None:
        with self._lock:
            has_client = self._client is not None
            seen = self._client_seen
        if not has_client or self._safe_stopped:
            return
        if time.monotonic() - seen > self.client_timeout_s:
            self.safe_stop(
                f"client silent for {self.client_timeout_s:.0f}s")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Alicat I/O daemon")
    parser.add_argument("--config", default=None)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--read-only", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_config(args.config)
    if args.demo:
        from .simulator import SimulatorBus

        bus = SimulatorBus(cfg.devices)
    else:
        from .bus import AlicatBus

        bus = AlicatBus(cfg)
    daemon = IoDaemon(cfg, bus, port=args.port, read_only=args.read_only)
    daemon.start()
    print(f"alicatd listening on 127.0.0.1:{daemon.port}", flush=True)
    try:
        while not daemon._stop.is_set():
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        daemon.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
