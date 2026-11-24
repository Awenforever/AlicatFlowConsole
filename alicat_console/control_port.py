"""A loopback control channel so an external driver reuses the running app's
serial link instead of stopping it.

Only 127.0.0.1, one JSON object per line, whitelisted commands, every command
audited in the log panel, and a hard hold limit with an automatic return to
zero.  It is off unless the app is started with --control-port.
"""
from __future__ import annotations

import json

from PySide6.QtCore import QObject
from PySide6.QtNetwork import QHostAddress, QTcpServer

MAX_HOLD_S = 30.0
# Per single command, as a fraction of full scale.  Small steps are what this
# rig tolerates while the flow path is still being characterised; the value is
# deliberately not a config file setting so nothing can widen it silently.
HARD_CAP_FRACTION = 0.10


class ControlServer(QObject):
    """Minimal command port: state / set / zero."""

    def __init__(self, window, port: int, parent=None):
        super().__init__(parent)
        self.window = window
        self.server = QTcpServer(self)
        self.server.newConnection.connect(self._accept)
        self._buffers: dict = {}
        if not self.server.listen(QHostAddress.LocalHost, int(port)):
            raise RuntimeError(
                f"控制口无法监听 127.0.0.1:{port}：{self.server.errorString()}")
        window._append_log("INFO", f"本机控制口已开启：127.0.0.1:{port}（仅本机）")

    # -- socket plumbing ------------------------------------------------
    def _accept(self) -> None:
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            self._buffers[socket] = b""
            socket.readyRead.connect(lambda s=socket: self._on_ready(s))
            socket.disconnected.connect(lambda s=socket: self._drop(s))

    def _drop(self, socket) -> None:
        self._buffers.pop(socket, None)
        try:
            socket.deleteLater()
        except RuntimeError:
            # Qt may already have destroyed the socket when the peer vanished.
            pass

    def _on_ready(self, socket) -> None:
        data = self._buffers.get(socket, b"") + bytes(socket.readAll())
        while b"\n" in data:
            line, data = data.split(b"\n", 1)
            reply = self._handle(line)
            socket.write((json.dumps(reply, ensure_ascii=False) + "\n").encode())
        self._buffers[socket] = data

    # -- commands -------------------------------------------------------
    def _snapshot(self, device_id: str) -> dict:
        snap = self.window._last_snapshots.get(device_id)
        if snap is None:
            return {}
        return {"online": bool(snap.online), "setpoint": snap.setpoint,
                "mass_flow": snap.mass_flow, "pressure": snap.pressure,
                "temperature": snap.temperature, "gas": snap.gas,
                "status": list(getattr(snap, "status", []) or [])}

    def _state(self) -> dict:
        return {
            "ok": True,
            "connected": bool(self.window.connected),
            "read_only": bool(self.window.read_only),
            "devices": [
                {"id": d.id, "unit": d.unit_id, "label": d.label,
                 "unit_text": d.unit, "full_scale": d.full_scale,
                 "max_setpoint": d.max_setpoint, "enabled": bool(d.enabled),
                 **self._snapshot(d.id)}
                for d in self.window.cfg.devices
            ],
        }

    def _handle(self, raw: bytes) -> dict:
        try:
            request = json.loads(raw.decode("utf-8", "replace") or "{}")
        except Exception as exc:
            return {"ok": False, "error": f"invalid json: {exc}"}
        command = str(request.get("cmd", "")).strip().lower()
        if command in ("reg_same", "reg_write"):
            engine = getattr(self.window, "engine", None)
            if engine is not None and getattr(engine, "read_only", False):
                return {"ok": False,
                        "error": "只读安全模式：控件口写寄存器被拒绝"}
        if command == "state":
            return self._state()
        if command == "reg":
            device_id = str(request.get("device", "")).strip()
            try:
                reg = int(request.get("reg"))
            except (TypeError, ValueError):
                return {"ok": False, "error": "reg must be an integer"}
            if not 1 <= reg <= 999:
                return {"ok": False, "error": "reg out of range"}
            try:
                line = self.window.read_device_register(device_id, reg)
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}
            return {"ok": True, "device": device_id, "register": reg,
                    "line": line}
        if command == "reg_same":
            device_id = str(request.get("device", "")).strip()
            try:
                reg = int(request.get("reg"))
            except (TypeError, ValueError):
                return {"ok": False, "error": "reg must be an integer"}
            try:
                result = self.window.write_device_register_same(device_id, reg)
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}
            self.window._append_log(
                "INFO", f"控制口：{device_id} 寄存器 {reg} 同值写回 "
                        f"{result['value']}（命令 {result['command']}）")
            return {"ok": True, **result}
        if command == "ls":
            device_id = str(request.get("device", "")).strip()
            try:
                return {"ok": True, "ls": self.window.read_device_units(device_id)}
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}
        if command == "table":
            device_id = str(request.get("device", "")).strip()
            try:
                return {"ok": True, "table": self.window.read_device_table(device_id)}
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}
        if command == "reg_write":
            device_id = str(request.get("device", "")).strip()
            try:
                reg = int(request.get("reg"))
                value = int(request.get("value"))
                expect = int(request.get("expect_current"))
            except (TypeError, ValueError):
                return {"ok": False,
                        "error": "reg, value and expect_current must be integers"}
            try:
                result = self.window.write_device_register(
                    device_id, reg, value, expect)
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}
            self.window._append_log(
                "INFO", f"控制口：{device_id} 寄存器 {reg} "
                        f"{result['current']} → {value}（命令 {result['command']}）")
            return {"ok": True, **result}
        if command == "gas":
            device_id = str(request.get("device", "")).strip()
            gas = str(request.get("gas", "")).strip()
            if not gas:
                return {"ok": False, "error": "gas is required"}
            if self.window.read_only:
                return {"ok": False, "error": "read-only mode refuses writes"}
            self.window.change_device_gas(device_id, gas)
            return {"ok": True, "device": device_id, "gas": gas,
                    "note": "queued; watch the log for the read-back result"}
        if command in ("set", "zero"):
            return self._write(request, command)
        return {"ok": False, "error": f"unknown command {command!r}"}

    def _write(self, request: dict, command: str) -> dict:
        window = self.window
        device_id = str(request.get("device", "")).strip()
        device = next((d for d in window.cfg.devices if d.id == device_id), None)
        if device is None:
            return {"ok": False, "error": f"unknown device {device_id!r}"}
        if window.read_only:
            return {"ok": False, "error": "read-only mode refuses writes"}
        if command == "zero":
            value = 0.0
        else:
            try:
                value = float(request.get("value"))
            except (TypeError, ValueError):
                return {"ok": False, "error": "value must be a number"}
        if value < 0:
            return {"ok": False, "error": "value must be >= 0"}
        limit = min(device.full_scale, device.max_setpoint) or 0.0
        if value > limit + 1e-12:
            return {"ok": False, "error": f"{value} above limit {limit}"}
        if value > limit * HARD_CAP_FRACTION + 1e-12:
            return {"ok": False,
                    "error": (f"{value} is more than {HARD_CAP_FRACTION:.0%} of "
                              f"full scale; this port only does small steps")}
        try:
            hold_s = float(request.get("hold_s", MAX_HOLD_S))
        except (TypeError, ValueError):
            hold_s = MAX_HOLD_S
        hold_s = max(0.0, min(MAX_HOLD_S, hold_s))
        window._run_control_step(device_id, value, hold_s)
        return {"ok": True, "device": device_id, "value": value,
                "auto_zero_in_s": hold_s}
