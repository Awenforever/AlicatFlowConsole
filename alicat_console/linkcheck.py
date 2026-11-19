"""Link-level self test: what the serial path actually does, byte by byte.

When a meter stops answering, "port busy" and "device silent" look the same
from the outside.  This module separates them: it opens each configured port,
listens passively, then polls every unit and records what came back - bytes,
latency and hex.  Nothing here writes to a device beyond the read-only poll.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import serial

from .protocol import build_poll
from .transport import list_serial_port_info, resolve_port_name


def _hex(data: bytes, limit: int = 96) -> str:
    if not data:
        return ""
    shown = data[:limit]
    text = " ".join(f"{byte:02X}" for byte in shown)
    return text + (" …" if len(data) > limit else "")


@dataclass
class PortReport:
    port_id: str
    configured: str
    resolved: str = ""
    adapter: str = ""
    opened: bool = False
    error: str = ""
    listen_bytes: int = 0
    listen_hex: str = ""
    polls: list[dict] = field(default_factory=list)
    # True when the port was already open inside this process and the
    # check reused that handle instead of fighting it for the COM name.
    reused: bool = False

    @property
    def answered(self) -> int:
        return sum(1 for poll in self.polls if poll["bytes"])

    def verdict(self) -> str:
        if not self.opened:
            return "串口打不开"
        prefix = "复用当前连接 · " if self.reused else ""
        return prefix + self._verdict_text()

    def _verdict_text(self) -> str:
        if self.responded():
            return "链路正常"
        if self.listen_bytes:
            return "有数据但不是轮询应答（设备在主动发送？）"
        return "串口可用但设备无任何回应"

    def responded(self) -> bool:
        return self.answered > 0


def adapter_label(port_name: str) -> str:
    """Describe the adapter behind a COM name (driver name, VID/PID, serial)."""
    target = (port_name or "").strip().upper()
    for info in list_serial_port_info():
        if (str(info.get("device", ""))).strip().upper() != target:
            continue
        parts = [str(info.get("description") or "")]
        vid = info.get("vid")
        pid = info.get("pid")
        if vid is not None and pid is not None:
            parts.append(f"VID_{vid:04X}&PID_{pid:04X}")
        if info.get("serial_number"):
            parts.append(str(info["serial_number"]))
        return " · ".join(part for part in parts if part)
    return ""


def check_link(port_cfgs, units: list[str], listen_s: float = 2.0,
               timeout_ms: int = 800, live=None, units_by_port=None) -> list[PortReport]:
    """Open each port, listen, then poll the given units.

    ``live`` maps port id to an already-open transport.  The diagnostics
    window runs inside the process that owns the ports, so opening them
    again would only produce "拒绝访问"; those ports are checked through
    the live handle and marked as reused.
    """
    reports: list[PortReport] = []
    live = live or {}
    for cfg in port_cfgs:
        report = PortReport(port_id=cfg.id, configured=cfg.port or "")
        transport = live.get(cfg.id)
        if transport is not None and getattr(transport, "is_open", False):
            report.reused = True
            report.opened = True
            report.resolved = getattr(transport, "resolved_port", "") or ""
            report.adapter = adapter_label(report.resolved)
            expected = None
            if units_by_port is not None:
                expected = units_by_port.get(cfg.id)
            for unit in units:
                entry = {"unit": unit, "bytes": 0, "hex": "",
                         "ms": None, "error": ""}
                if expected is not None and unit not in expected:
                    # A unit that is not wired to this port cannot answer
                    # here; saying so beats reporting a timeout as a fault.
                    entry["not_on_this_port"] = True
                    report.polls.append(entry)
                    continue
                started = time.monotonic()
                try:
                    line = transport.transact(build_poll(unit))
                    entry["ms"] = round((time.monotonic() - started) * 1000.0, 1)
                    entry["bytes"] = len(line) + 1
                    entry["hex"] = _hex((line + chr(13)).encode("ascii", "replace"))
                except Exception as exc:
                    entry["error"] = f"{type(exc).__name__}: {exc}"
                report.polls.append(entry)
            reports.append(report)
            continue
        try:
            name = resolve_port_name(cfg)
        except Exception as exc:
            report.error = f"端口定位失败：{exc}"
            reports.append(report)
            continue
        report.resolved = name or ""
        report.adapter = adapter_label(name)
        handle = serial.Serial()
        handle.port = name
        handle.baudrate = getattr(cfg, "baud", 19200)
        handle.timeout = max(0.05, timeout_ms / 1000.0)
        handle.write_timeout = max(0.05, timeout_ms / 1000.0)
        try:
            handle.open()
            handle.dtr = True
            handle.rts = True
            report.opened = True
        except Exception as exc:
            report.error = f"{type(exc).__name__}: {exc}"
            reports.append(report)
            continue
        try:
            # 1. passive listen: does anything arrive without being asked?
            handle.reset_input_buffer()
            deadline = time.monotonic() + max(0.2, listen_s)
            heard = bytearray()
            while time.monotonic() < deadline:
                waiting = handle.in_waiting
                if waiting:
                    heard.extend(handle.read(waiting))
                time.sleep(0.05)
            report.listen_bytes = len(heard)
            report.listen_hex = _hex(bytes(heard))
            # A meter silently drops the first frame after the port opens,
            # which is exactly how a live device got reported as dead.  Wake
            # the line up first, then give each unit two tries.
            try:
                handle.reset_input_buffer()
                handle.write((build_poll(units[0]) + "\r").encode("ascii"))
                handle.flush()
                time.sleep(0.25)
                handle.reset_input_buffer()
            except Exception:
                pass
            # 2. poll each unit and record exactly what comes back
            for unit in units:
                entry = {"unit": unit, "bytes": 0, "hex": "",
                         "ms": None, "error": "", "attempts": 0}
                started = time.monotonic()
                try:
                    got = bytearray()
                    for attempt in range(2):
                        handle.reset_input_buffer()
                        handle.write((build_poll(unit) + "\r").encode("ascii"))
                        handle.flush()
                        deadline = time.monotonic() + max(0.1, timeout_ms / 1000.0)
                        while time.monotonic() < deadline:
                            waiting = handle.in_waiting
                            if waiting:
                                got.extend(handle.read(waiting))
                                if got.endswith(b"\r") or got.endswith(b"\n"):
                                    break
                            else:
                                time.sleep(0.01)
                        if got:
                            break
                    entry["bytes"] = len(got)
                    entry["hex"] = _hex(bytes(got))
                    entry["attempts"] = entry.get("attempts", 0)
                    if got:
                        entry["ms"] = round((time.monotonic() - started) * 1000.0, 1)
                except Exception as exc:
                    entry["error"] = f"{type(exc).__name__}: {exc}"
                report.polls.append(entry)
        finally:
            try:
                handle.close()
            except Exception:
                pass
        reports.append(report)
    return reports


def link_check(cfg, output=None, live=None) -> dict:
    """Configured ports only: the fast question is "why is nothing answering"."""
    units = sorted({d.unit_id for d in cfg.devices if d.enabled and d.unit_id})
    units_by_port = {}
    for device in cfg.devices:
        if device.enabled and device.port_id and device.unit_id:
            units_by_port.setdefault(device.port_id, set()).add(device.unit_id)
    reports = check_link(cfg.ports, units or ["A"], live=live,
                         units_by_port=units_by_port)
    payload = {
        "app": "AlicatFlowConsole",
        "mode": "link-check",
        "units": units,
        "ports": [
            {
                "port_id": item.port_id,
                "configured": item.configured,
                "resolved": item.resolved,
                "adapter": item.adapter,
                "opened": item.opened,
                "reused": item.reused,
                "error": item.error,
                "verdict": item.verdict(),
                "listen_bytes": item.listen_bytes,
                "listen_hex": item.listen_hex,
                "polls": item.polls,
            }
            for item in reports
        ],
    }
    payload["ok"] = any(item.responded() for item in reports)
    return payload
