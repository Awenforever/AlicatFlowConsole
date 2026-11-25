"""Headless bench checks that need a real bus (SSH-friendly).

setpoint_check writes each online device CURRENT setpoint back and verifies
the readback, then closes and reopens the link.  Writing the same value keeps
the valve where it already is, so the check exercises the write path without
changing the experiment.
"""
from __future__ import annotations

import json
import time
from datetime import datetime


def setpoint_check(config_file: str | None = None,
                   output: str | None = None) -> int:
    from .bus import AlicatBus
    from .config import config_path, load_config
    from .engine import Engine

    cfg = load_config(config_file)
    bus = AlicatBus(cfg, read_only=False)
    logs: list[str] = []
    engine = Engine(cfg, bus, log_cb=lambda level, msg: logs.append(level + " " + msg))
    result: dict = {
        "app": "AlicatFlowConsole",
        "mode": "setpoint-check",
        "time": datetime.now().isoformat(timespec="seconds"),
        "config": str(config_file or config_path()),
        "devices": [],
        "reconnect": {},
        "logs": logs,
    }
    connected = engine.connect()
    result["connect_ok"] = bool(connected.connected)
    result["connect_message"] = connected.message
    result["port_errors"] = dict(getattr(bus, "port_errors", {}))
    if not connected.connected:
        _write(result, output)
        return 1

    snaps = {snap.device_id: snap for snap in engine.poll_all()}
    for device in cfg.devices:
        snap = snaps.get(device.id)
        if snap is None or not snap.online:
            result["devices"].append({"device": device.id, "online": False,
                                      "error": getattr(snap, "error", "")})
            continue
        before = float(snap.setpoint or 0.0)
        ok, message = engine.manual_setpoint(device.id, before)
        time.sleep(0.35)
        after = next((s for s in engine.poll_all()
                      if s.device_id == device.id), None)
        readback = None if after is None else after.setpoint
        result["devices"].append({
            "device": device.id,
            "unit_id": device.unit_id,
            "online": bool(snap.online),
            "before": before,
            "write_ok": bool(ok),
            "write_message": message,
            "readback": readback,
            "verified": readback is not None and abs(float(readback) - before) < 0.05,
        })

    engine.disconnect()
    time.sleep(1.2)
    second = engine.connect()
    result["reconnect"]["connect_ok"] = bool(second.connected)
    result["reconnect"]["message"] = second.message
    rounds = []
    for _ in range(3):
        rounds.append([{"device": s.device_id, "online": s.online,
                        "setpoint": s.setpoint} for s in engine.poll_all()])
        time.sleep(0.25)
    result["reconnect"]["rounds"] = rounds
    engine.disconnect()
    _write(result, output)
    return 0 if any(row.get("online") for row in result["devices"]) else 2


def _write(result: dict, output: str | None) -> None:
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    if output:
        from pathlib import Path

        Path(output).write_text(text, encoding="utf-8")


def modbus_probe(config_file=None, output=None):
    """Read-only Modbus RTU verification on the real bus."""
    from .config import config_path, load_config
    from .modbus_bus import (ModbusBus, READING_COUNT, REG_FW_MAJOR,
                             REG_READING_INFO, REG_READINGS, REG_SETPOINT,
                             REG_STATUS, READING_INFO_STRIDE)
    from .models import DeviceConfig

    cfg = load_config(config_file)
    result = {
        "app": "AlicatFlowConsole",
        "mode": "modbus-probe",
        "time": datetime.now().isoformat(timespec="seconds"),
        "config": str(config_file or config_path()),
        "ports": [],
    }
    for port_cfg in cfg.ports:
        if getattr(port_cfg, "protocol", "ascii").lower() != "modbus":
            result["ports"].append({"port_id": port_cfg.id,
                                    "port": port_cfg.port,
                                    "skipped": "protocol is ascii"})
            continue
        bus = ModbusBus(cfg)
        entry = {"port_id": port_cfg.id, "port": port_cfg.port, "slaves": []}
        for index in range(1, 27):
            probe = DeviceConfig(id="probe", label="probe", gas="",
                                 port_id=port_cfg.id,
                                 unit_id=chr(ord("A") + index - 1))
            try:
                fw = bus._read(probe, REG_FW_MAJOR, 4)
            except Exception:
                continue
            row = {"slave": index, "unit": probe.unit_id,
                   "firmware": str(fw[0]) + "v" + str(fw[1]).zfill(2)}
            try:
                from .modbus import FloatPair
                regs = bus._read(probe, REG_READINGS, READING_COUNT * 2)
                row["readings"] = [FloatPair(regs[i * 2], regs[i * 2 + 1]).value()
                                   for i in range(READING_COUNT)]
            except Exception as exc:
                row["readings_error"] = str(exc)
            try:
                row["types"] = [bus._read(probe, REG_READING_INFO + READING_INFO_STRIDE * i, 1)[0]
                                for i in range(READING_COUNT)]
            except Exception as exc:
                row["types_error"] = str(exc)
            try:
                row["setpoint_regs"] = bus._read(probe, REG_SETPOINT, 2)
                row["status_regs"] = bus._read(probe, REG_STATUS, 2)
            except Exception as exc:
                row["status_error"] = str(exc)
            entry["slaves"].append(row)
        bus.disconnect()
        result["ports"].append(entry)
    _write(result, output)
    return 0


def modbus_setpoint_check(config_file=None, output=None):
    """Write the current Modbus setpoint back (same value), verify readback."""
    from .config import config_path, load_config
    from .modbus_bus import ModbusBus

    cfg = load_config(config_file)
    result = {"app": "AlicatFlowConsole", "mode": "modbus-setpoint-check",
              "time": datetime.now().isoformat(timespec="seconds"),
              "config": str(config_file or config_path()), "devices": []}
    try:
        bus = ModbusBus(cfg)
    except Exception as exc:
        result["error"] = str(exc)
        _write(result, output)
        return 1
    modbus_ports = {p.id for p in cfg.ports
                    if getattr(p, "protocol", "ascii").lower() == "modbus"}
    for device in cfg.devices:
        if not getattr(device, "enabled", True) or device.port_id not in modbus_ports:
            continue
        row = {"device": device.id, "unit_id": device.unit_id}
        try:
            before = bus.poll_device(device).numeric[4]
            row["before"] = before
            bus.set_setpoint(device, before)
            after = bus.poll_device(device).numeric[4]
            row["readback"] = after
            row["verified"] = abs(float(after) - float(before)) < 0.05
        except Exception as exc:
            row["error"] = str(exc)
        result["devices"].append(row)
    bus.disconnect()
    _write(result, output)
    return 0 if any(d.get("verified") for d in result["devices"]) else 2


def modbus_hold_check(config_file=None, output=None):
    """Exercise the Modbus Hold Valve command (close, then cancel)."""
    from .config import config_path, load_config
    from .modbus_bus import ModbusBus

    cfg = load_config(config_file)
    result = {"app": "AlicatFlowConsole", "mode": "modbus-hold-check",
              "time": datetime.now().isoformat(timespec="seconds"),
              "config": str(config_file or config_path()), "devices": []}
    bus = ModbusBus(cfg)
    modbus_ports = {p.id for p in cfg.ports
                    if getattr(p, "protocol", "ascii").lower() == "modbus"}
    for device in cfg.devices:
        if not getattr(device, "enabled", True) or device.port_id not in modbus_ports:
            continue
        row = {"device": device.id, "unit_id": device.unit_id}
        try:
            before = bus.poll_device(device)
            row["before"] = {"flow": before.numeric[3], "setpoint": before.numeric[4],
                             "status": list(before.status)}
            bus.hold_closed(device)
            held = bus.poll_device(device)
            row["held"] = {"flow": held.numeric[3], "setpoint": held.numeric[4],
                           "status": list(held.status)}
            bus.cancel_hold(device)
            after = bus.poll_device(device)
            row["after"] = {"flow": after.numeric[3], "setpoint": after.numeric[4],
                            "status": list(after.status)}
            row["ok"] = True
        except Exception as exc:
            row["error"] = str(exc)
        result["devices"].append(row)
    bus.disconnect()
    _write(result, output)
    return 0 if any(d.get("ok") for d in result["devices"]) else 2


def scan_hardware(config_file=None, output=None):
    """Sweep every present COM port for responding Alicat units."""
    from .bus import AlicatBus
    from .config import config_path
    from .models import AppConfig, DeviceConfig, PortConfig
    from .portinfo import present_ports
    from .protocol import parse_frame

    ports = present_ports()
    result = {"app": "AlicatFlowConsole", "mode": "scan",
              "time": datetime.now().isoformat(timespec="seconds"),
              "config": str(config_file or config_path()),
              "ports": sorted(ports.keys()), "found": []}
    scan_ports = []
    scan_devices = []
    for index, port in enumerate(sorted(ports.keys())):
        port_id = "scan" + str(index)
        scan_ports.append(PortConfig(id=port_id, port=port))
        scan_devices.append(DeviceConfig(id="probe_" + port_id, label="probe",
                                         gas="", port_id=port_id, unit_id="A"))
    cfg = AppConfig(profile_name="scan", ports=scan_ports, devices=scan_devices)
    bus = AlicatBus(cfg)
    try:
        bus.connect()
    except Exception as exc:
        result["connect_error"] = str(exc)
    result["port_errors"] = dict(getattr(bus, "port_errors", {}))
    try:
        rows = bus.scan()
    except Exception as exc:
        rows = []
        result["scan_error"] = str(exc)
    for row in rows:
        raw = (row.get("raw") or "").strip()
        item = {"port": row.get("port") or row.get("port_id"),
                "unit": row.get("unit_id"), "raw": raw}
        try:
            frame = parse_frame(raw, row.get("unit_id"))
            item["gas"] = frame.gas
            item["numeric"] = list(frame.numeric)
            item["status"] = list(frame.status)
        except Exception as exc:
            item["parse_error"] = str(exc)
        result["found"].append(item)
    bus.disconnect()
    _write(result, output)
    return 0 if result["found"] else 2
