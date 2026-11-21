"""Streaming probe: does this unit stream, and can we put it back?

Streaming on Alicat works by temporarily giving the unit the special address
@ (start: <id>@=@, stop: @@=<id>).  That is a danger-tier operation: if the
restore fails the unit stops answering its old address.  This script therefore
does one device at a time, always attempts the restore, and verifies a normal
poll afterwards.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))

import serial  # noqa: E402

from alicat_console.config import load_config  # noqa: E402


def port_name(cfg, port_id: str) -> str:
    for port in cfg.ports:
        if port.id == port_id:
            return getattr(port, "port", "") or ""
    return ""


def read_for(ser, seconds: float) -> bytes:
    end = time.monotonic() + seconds
    chunks = bytearray()
    while time.monotonic() < end:
        data = ser.read(4096)
        if data:
            chunks.extend(data)
    return bytes(chunks)


def poll_ok(ser, unit: str, attempts: int = 6) -> tuple[bool, bytes]:
    last = b""
    for _ in range(attempts):
        ser.reset_input_buffer()
        ser.write((unit + "\r").encode())
        time.sleep(0.12)
        last = ser.read(512)
        if last.startswith(unit.encode()):
            return True, last
    return False, last


def probe(cfg, device) -> dict:
    name = port_name(cfg, device.port_id)
    result = {"unit": device.unit_id, "port": name, "started": False,
              "bytes": 0, "restored": False, "baseline": "", "note": ""}
    if not name:
        result["note"] = "no port"
        return result
    ser = serial.Serial(name, 19200, timeout=0.05, write_timeout=0.5)
    try:
        ok, frame = poll_ok(ser, device.unit_id)
        result["baseline"] = frame.decode("ascii", "replace").strip()
        if not ok:
            result["note"] = "device did not answer the baseline poll"
            return result
        command = f"{device.unit_id}@=@"
        ser.reset_input_buffer()
        ser.write((command + "\r").encode())
        time.sleep(0.05)
        streamed = read_for(ser, 0.4)
        result["bytes"] = len(streamed)
        result["started"] = len(streamed) > 40
        result["sample"] = streamed[:160].decode("ascii", "replace")
        # restore, then prove the unit answers its own address again
        ser.write(("@@=" + device.unit_id + "\r").encode())
        time.sleep(0.25)
        ok2, frame2 = poll_ok(ser, device.unit_id)
        result["restored"] = ok2
        result["after"] = frame2.decode("ascii", "replace").strip()
        if not ok2:
            # one more careful attempt before reporting a stranded address
            time.sleep(0.5)
            ser.write(("@@=" + device.unit_id + "\r").encode())
            time.sleep(0.4)
            ok3, frame3 = poll_ok(ser, device.unit_id, attempts=10)
            result["restored"] = ok3
            result["after"] = frame3.decode("ascii", "replace").strip()
    finally:
        ser.close()
    return result


def main() -> int:
    cfg = load_config(ROOT / "config.rig.json")
    only = sys.argv[1].upper() if len(sys.argv) > 1 else ""
    out = []
    for device in cfg.devices:
        if only and device.unit_id.upper() != only:
            continue
        if not device.enabled:
            continue
        result = probe(cfg, device)
        out.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        time.sleep(0.3)
    (ROOT / "runtime" / "stream-probe.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if all(r["restored"] for r in out) else 3


if __name__ == "__main__":
    raise SystemExit(main())
