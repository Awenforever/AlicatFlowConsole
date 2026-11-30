"""Per-device capability profile, derived from what the unit says about itself.

The device answers ??D* with a data dictionary and ??M* with its nameplate.
Those two answers are the authority: a profile built from them tells the
console what this exact unit can do instead of assuming every Alicat speaks
the same dialect.
"""
from __future__ import annotations

from typing import Any

from alicat_console.protocol import parse_data_table, parse_manufacturer

# Writes are graded by what they cost the hardware, not by what they do.
WRITE_TIERS = {
    "setpoint": "safe",      # volatile, no EEPROM
    "hold": "safe",
    "shut": "safe",
    "poll": "read",
    "gas": "config",         # EEPROM
    "units": "config",       # EEPROM
    "tare": "config",        # EEPROM
    "address": "danger",     # can strand the unit
    "baud": "danger",
    "firmware": "danger",
}


def tier_of(command: str) -> str:
    return WRITE_TIERS.get((command or "").lower(), "danger")


def build_profile(info: dict[str, Any] | None,
                  table_rows: Any = None,
                  manufacturer_rows: Any = None) -> dict[str, Any]:
    info = info or {}
    profile: dict[str, Any] = {
        "model": "", "serial": "", "firmware": "",
        "dialect": info.get("dialect", ""),
        "fields": {}, "limits": {}, "commands": ["poll", "setpoint"],
        "notes": [],
    }
    if info.get("firmware"):
        profile["firmware"] = str(info["firmware"])
    supported = info.get("supported") or {}
    if isinstance(supported, dict):
        if supported.get("control", True):
            profile["commands"].append("setpoint")
        if supported.get("ls"):
            profile["commands"].append("ls")
        if supported.get("lv"):
            profile["commands"].append("lv")

    table = parse_data_table(table_rows) if table_rows else {}
    for name, spec in table.items():
        profile["fields"][name] = spec.get("unit", "")
        low, high = spec.get("min"), spec.get("max")
        if low not in (None, "") or high not in (None, ""):
            profile["limits"][name] = {"min": low, "max": high}

    if manufacturer_rows:
        details = parse_manufacturer(manufacturer_rows)
        for key in ("model", "serial"):
            value = details.get(key) or details.get(key.capitalize())
            if value:
                profile[key] = str(value)

    if not profile["fields"]:
        profile["notes"].append("设备未提供数据字典，能力按通用 MFC 处理。")
    if profile["firmware"].startswith("GP"):
        profile["notes"].append("GP07 固件：设定值使用刻度，VE/LV/LS 可能不支持。")
    return profile
