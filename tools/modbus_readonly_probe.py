"""Read-only Modbus probe: prove the register map on a real instrument.

No writes. Run on the bench with:
    python tools/modbus_readonly_probe.py --config <cfg.json>
It prints the float block, the reading-type map and the identity registers.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from alicat_console.config import load_config
from alicat_console.modbus_bus import (ModbusBus, READING_COUNT, REG_FW_MAJOR,
                                       REG_READING_INFO, REG_READINGS,
                                       READING_INFO_STRIDE, REG_SETPOINT, REG_STATUS)


def probe(cfg_path: str) -> list[dict]:
    cfg = load_config(cfg_path)
    bus = ModbusBus(cfg)
    out: list[dict] = []
    for device in cfg.devices:
        if not getattr(device, "enabled", True):
            continue
        row = {"device": device.id, "unit": device.unit_id,
               "slave": ModbusBus.slave_address(device)}
        try:
            regs = bus._read(device, REG_READINGS, READING_COUNT * 2)
            from alicat_console.modbus import FloatPair
            row["readings"] = [FloatPair(regs[i * 2], regs[i * 2 + 1]).value()
                               for i in range(READING_COUNT)]
        except Exception as exc:
            row["readings_error"] = str(exc)
        try:
            types = [bus._read(device, REG_READING_INFO + READING_INFO_STRIDE * i, 1)[0]
                     for i in range(READING_COUNT)]
            row["types"] = types
        except Exception as exc:
            row["types_error"] = str(exc)
        for key, address, count in (("setpoint", REG_SETPOINT, 2),
                                    ("status", REG_STATUS, 2),
                                    ("firmware", REG_FW_MAJOR, 4)):
            try:
                row[key] = bus._read(device, address, count)
            except Exception as exc:
                row[key + "_error"] = str(exc)
        out.append(row)
    bus.disconnect()
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--json", default="")
    args = parser.parse_args()
    rows = probe(args.config)
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    if args.json:
        Path(args.json).write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                                   encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
