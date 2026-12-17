"""Independent, read-only Alicat discovery and connection planning.

Scanning is deliberately separate from EngineWorker.connect: a user can scan
the serial ports before any device is connected, select the meters, and only
then create/connect the configured device list.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

from PySide6.QtCore import QThread, Signal

from .models import AppConfig, PortConfig
from .protocol import (
    build_control_variable, build_data_frame_query, build_firmware,
    build_manufacturer, build_setpoint_query, data_table_unit,
    infer_setpoint_decimals, parse_frame,
)
from .transport import SerialTransport, list_serial_port_info


@dataclass
class DiscoveredDevice:
    port: str
    description: str
    unit_id: str
    gas: str = ""
    pressure: float | None = None
    temperature: float | None = None
    mass_flow: float | None = None
    setpoint: float | None = None
    status: list[str] = field(default_factory=list)
    firmware: str = ""
    control: str = ""
    manufacturer: str = ""
    setpoint_raw: str = ""
    # Never taken from LS: that field is a display format code.  A scanned
    # device arrives with no confirmed range; the operator or the ??D* table
    # supplies it before any write is allowed.
    full_scale: float | None = None
    unit: str = ""
    decimals: int = 4
    raw: str = ""
    selected: bool = True
    connected: bool = False


@dataclass
class DiscoveryResult:
    devices: list[DiscoveredDevice] = field(default_factory=list)
    ports: list[dict[str, Any]] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)


def _read_info(transport: SerialTransport, unit_id: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, command in (
        ("firmware", build_firmware(unit_id)),
        ("control", build_control_variable(unit_id)),
        ("setpoint", build_setpoint_query(unit_id)),
        ("manufacturer", build_manufacturer(unit_id)),
    ):
        try:
            out[key] = transport.transact(command, timeout_ms=160, retries=0)
        except Exception:
            out[key] = ""
    return out


def parse_ls_tail(raw: str) -> tuple[float | None, str]:
    """(format code, unit text) from an LS answer, or (None, "").

    The Primer orders LS as "ID, current setpoint, requested setpoint, unit
    number, unit label".  The unit number is a display format code, NOT the
    full scale: a 500 SCCM meter answers "12" here, and its own ??D* table
    lists the setpoint field as width/decimals "012 02".  Reading it as a
    range (the behaviour before 2026-12-08) capped writes at 12 SCCM
    while the nameplate said 500.

    The range is therefore left to the caller: it comes from the ??D* table
    (old firmware prints min/max) or from the operator, never from this field.
    """
    tokens = str(raw or "").split()
    if len(tokens) < 4:
        return None, ""
    unit = tokens[-1].strip()
    try:
        code = float(tokens[-2])
    except ValueError:
        return None, unit
    return code, unit


def _candidate_bauds(cfg: AppConfig, port: str) -> list[int]:
    """Baud rates to try for one port, most likely first.

    A port already configured in the profile leads with its own baud; the
    rest of the Alicat-supported set follows so a device whose interface was
    reprogrammed still turns up in the scan.
    """
    standard = [19200, 9600, 38400, 57600, 115200]
    chosen: list[int] = []
    for port_cfg in getattr(cfg, "ports", []) or []:
        same_port = (port_cfg.port or "").strip().upper() == port.strip().upper()
        if same_port and port_cfg.baud:
            chosen.append(int(port_cfg.baud))
    for baud in standard:
        if baud not in chosen:
            chosen.append(baud)
    return chosen


def _data_table_unit(transport: SerialTransport, unit_id: str) -> str:
    """Engineering unit from a device's ??D* table; "" when unavailable."""
    try:
        rows = transport.transact_lines(
            build_data_frame_query(unit_id), timeout_ms=1200,
            max_lines=44, quiet_ms=260)
        fallback = data_table_unit(rows, "mass")
    except Exception:
        return ""
    return "" if not fallback or fallback == "_" else fallback


def _probe_port(transport: SerialTransport, port: str, description: str,
                result: "DiscoveryResult", stopped: Callable[[], bool],
                progress: Callable[[str], None] | None) -> int:
    """Probe Unit A-Z on one open transport; return how many responded."""
    found = 0
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        if stopped():
            result.issues.append("扫描已取消。")
            break
        try:
            line = transport.probe(letter, timeout_ms=150)
            if line is None:
                continue
            frame = parse_frame(line, letter)
        except Exception:
            continue
        if not frame.numeric:
            continue
        info_raw = _read_info(transport, letter)
        # LS only tells us the display unit; the range must come from the
        # device table or the operator (see parse_ls_tail).
        _format_code, unit_text = parse_ls_tail(
            info_raw.get("setpoint", ""))
        if not unit_text:
            # GP07 firmware does not answer LS; its ??D* table still reports
            # the engineering unit of the mass-flow row, the same fallback the
            # engine uses when polling such a unit.
            unit_text = _data_table_unit(transport, letter)
        full_scale = None
        result.devices.append(DiscoveredDevice(
            port=port,
            description=description,
            unit_id=letter,
            gas=frame.gas,
            pressure=frame.pressure,
            temperature=frame.temperature,
            mass_flow=frame.mass_flow,
            setpoint=frame.setpoint,
            status=list(frame.status),
            firmware=info_raw.get("firmware", ""),
            control=info_raw.get("control", ""),
            manufacturer=info_raw.get("manufacturer", ""),
            setpoint_raw=info_raw.get("setpoint", ""),
            full_scale=full_scale,
            unit=unit_text,
            decimals=infer_setpoint_decimals(line, frame.setpoint_index),
            raw=line,
        ))
        found += 1
        if progress:
            progress(f"{port} @ {transport.cfg.baud}: 发现 Unit {letter} · {frame.gas}")
    return found


def scan_ports(cfg: AppConfig, demo: bool = False,
               progress: Callable[[str], None] | None = None,
               cancelled: Callable[[], bool] | None = None,
               skip_ports: set[str] | None = None) -> DiscoveryResult:
    """Probe all available serial ports A-Z without opening a control session.

    The cancelled callback is polled between ports and unit probes, so closing
    the scan dialog does not have to wait for the entire physical scan.
    """
    result = DiscoveryResult()
    skipped = {str(port).strip().upper() for port in (skip_ports or set()) if port}

    def stopped() -> bool:
        return bool(cancelled and cancelled())

    if stopped():
        result.issues.append("扫描已取消。")
        return result
    if demo:
        for index, device in enumerate(d for d in cfg.devices if d.enabled):
            if stopped():
                result.issues.append("扫描已取消。")
                return result
            result.devices.append(DiscoveredDevice(
                port="DEMO",
                description="内置模拟器 · 无需串口",
                unit_id=device.unit_id,
                gas=device.gas,
                pressure=101.3,
                temperature=24.0,
                mass_flow=0.0,
                setpoint=0.0,
                firmware="10v05",
                control="mass_flow",
                manufacturer="Alicat Scientific (simulated)",
                decimals=device.decimals,
                raw=f"{device.unit_id} 101.3 24.0 0.000 0.000 0.000 {device.gas}",
            ))
        result.ports = [{"device": "DEMO", "description": "内置模拟器"}]
        if progress:
            progress(f"模拟模式：发现 {len(result.devices)} 台设备")
        return result

    infos = list_serial_port_info()
    result.ports = infos
    if not infos:
        result.issues.append("系统没有枚举到任何串口。请检查 USB/串口驱动。")
        return result

    for port_index, info in enumerate(infos, start=1):
        if stopped():
            result.issues.append("扫描已取消。")
            break
        port = str(info.get("device", ""))
        if port.strip().upper() in skipped:
            continue
        # Alicat interfaces can be set to 9600/19200/38400.  Scanning only at
        # the factory default missed every unit whose baud had been changed.
        bauds = _candidate_bauds(cfg, port)
        description = " ".join(
            str(info.get(k, "")) for k in ("description", "manufacturer", "product")
            if info.get(k)
        ).strip()
        if progress:
            progress(f"扫描 {port}（{port_index}/{len(infos)}）…")
        baud_errors: list[str] = []
        found_any = False
        for baud in bauds:
            port_cfg = PortConfig(
                id=f"scan_{port_index}", port=port, baud=baud,
                timeout_ms=120, retries=0,
            )
            candidate = SerialTransport(port_cfg, read_only=True)
            try:
                candidate.open()
            except Exception as exc:
                baud_errors.append(f"{baud} bps: {exc}")
                continue
            if progress and len(bauds) > 1:
                progress(f"{port}: 以 {baud} bps 探测…")
            found_here = 0
            try:
                found_here = _probe_port(
                    candidate, port, description, result, stopped, progress)
            finally:
                candidate.close()
            if found_here:
                found_any = True
                break
            if stopped():
                break
        if not found_any and not stopped():
            if baud_errors and len(baud_errors) == len(bauds):
                result.issues.append(f"{port}: " + "；".join(baud_errors))
            elif progress:
                progress(f"{port}: {len(bauds)} 个波特率均无响应")

        if stopped():
            result.issues.append("扫描已取消。")
            break
        time.sleep(0.02)
    return result


class DiscoveryWorker(QThread):
    finished = Signal(object)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, cfg: AppConfig, demo: bool = False, parent=None,
                 skip_ports: set[str] | None = None):
        super().__init__(parent)
        self.cfg = cfg
        self.demo = demo
        self.skip_ports = set(skip_ports or set())
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        try:
            result = scan_ports(
                self.cfg, demo=self.demo, progress=self.progress.emit,
                cancelled=lambda: self._cancelled, skip_ports=self.skip_ports,
            )
            self.finished.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))
