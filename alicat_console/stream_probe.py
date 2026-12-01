"""One-shot streaming probe, driven from the packaged exe.

Alicat streaming temporarily re-addresses a unit as @ (start: <id>@=@,
stop: @@=<id>).  That is a danger-tier operation, so this runs one unit at a
time, always attempts the restore and proves the unit answers its own address
before moving on.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import serial

from .config import app_data_dir, load_config
import contextlib


def _port_name(cfg, port_id: str) -> str:
    for port in cfg.ports:
        if port.id == port_id:
            return getattr(port, "port", "") or ""
    return ""


def _read_for(ser, seconds: float) -> bytes:
    end = time.monotonic() + seconds
    chunks = bytearray()
    while time.monotonic() < end:
        data = ser.read(4096)
        if data:
            chunks.extend(data)
    return bytes(chunks)


def _poll_ok(ser, unit: str, attempts: int = 6) -> tuple[bool, bytes]:
    last = b""
    for _ in range(attempts):
        ser.reset_input_buffer()
        ser.write((unit + "\r").encode())
        time.sleep(0.12)
        last = ser.read(512)
        if last.startswith(unit.encode()):
            return True, last
    return False, last


def probe_unit(cfg, device) -> dict:
    name = _port_name(cfg, device.port_id)
    result = {"unit": device.unit_id, "port": name, "started": False,
              "bytes": 0, "restored": False, "baseline": "", "sample": "",
              "still_answers": None,
              "after": "", "note": ""}
    if not name:
        result["note"] = "no port configured"
        return result
    try:
        ser = serial.Serial(name, 19200, timeout=0.05, write_timeout=0.5)
    except (serial.SerialException, OSError) as exc:
        # No hardware here is normal; a raw traceback told the operator nothing.
        result["note"] = "cannot open %s: %s" % (name, exc)
        return result
    started = False
    try:
        ok, frame = _poll_ok(ser, device.unit_id)
        result["baseline"] = frame.decode("ascii", "replace").strip()
        if not ok:
            result["note"] = "no answer to the baseline poll; skipped"
            return result
        ser.reset_input_buffer()
        ser.write((f"{device.unit_id}@=@" + "\r").encode())
        started = True
        time.sleep(0.05)
        streamed = _read_for(ser, 1.2)
        result["bytes"] = len(streamed)
        result["started"] = len(streamed) > 40
        result["sample"] = streamed[:200].decode("ascii", "replace")
        # If the unit still answers its own address, the start command was
        # ignored; if it went silent, the address did change even when no
        # stream bytes arrived.  That distinction is the whole question.
        ser.reset_input_buffer()
        ser.write((device.unit_id + "\r").encode())
        time.sleep(0.15)
        echo = ser.read(256)
        result["still_answers"] = echo.startswith(device.unit_id.encode())
        ser.write(("@@=" + device.unit_id + "\r").encode())
        time.sleep(0.25)
        ok2, frame2 = _poll_ok(ser, device.unit_id)
        if not ok2:
            time.sleep(0.5)
            ser.write(("@@=" + device.unit_id + "\r").encode())
            time.sleep(0.4)
            ok2, frame2 = _poll_ok(ser, device.unit_id, attempts=10)
        result["restored"] = ok2
        result["after"] = frame2.decode("ascii", "replace").strip()
    except Exception as exc:  # noqa: BLE001 - survey must survive one bad unit
        result["note"] = "%s: %s" % (type(exc).__name__, exc)
        if started:
            # The unit may be streaming under the @ address: always try to give
            # it its own address back before leaving.
            with contextlib.suppress(Exception):
                ser.write(("@@=" + device.unit_id + "\r").encode())
                time.sleep(0.3)
                result["restored"] = _poll_ok(ser, device.unit_id, attempts=10)[0]
    finally:
        with contextlib.suppress(Exception):
            ser.close()
    return result


def run(config_path, only: str = "") -> int:
    cfg = load_config(config_path)
    out = []
    for device in cfg.devices:
        if not device.enabled:
            continue
        if only and device.unit_id.upper() != only.upper():
            continue
        try:
            result = probe_unit(cfg, device)
        except Exception as exc:  # noqa: BLE001 - one unit must not end the run
            result = {"unit": device.unit_id, "port": _port_name(cfg, device.port_id),
                      "restored": False, "note": "%s: %s" % (type(exc).__name__, exc)}
        out.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        time.sleep(0.3)
    path = Path(app_data_dir()) / "stream-probe.json"
    with contextlib.suppress(OSError):
        path.write_text(json.dumps(out, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    return 0 if all(r["restored"] for r in out) else 3
