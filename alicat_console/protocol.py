"""Alicat ASCII protocol helpers.

Commands are deliberately simple and documented:
  unit_id + CR              poll
  unit_id S value + CR      setpoint
  unit_id C + CR            cancel valve hold
  unit_id HC + CR           hold valves closed
  unit_id VE + CR           firmware
  unit_id LV + CR           loop/control variable
  unit_id LS + CR           query setpoint + units (9v00+)
"""
from __future__ import annotations

import re
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from .models import CRITICAL_STATUS, STATUS_CODES, DeviceConfig, Frame

EOL = "\r"
_NUM_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")

# Loop-control variable values from the Serial Primer.
CONTROL_VARIABLES = {
    36: "volumetric_flow",
    37: "mass_flow",
    34: "abs_pressure",
    38: "gauge_pressure",
    39: "diff_pressure",
    345: "second_abs_pressure",
    353: "second_gauge_pressure",
    361: "second_diff_pressure",
}

GAS_ALIASES = {
    "METHANE": "CH4",
    "ETHYLENE": "C2H4",
    "NITROGEN": "N2",
    "AIR": "AIR",
}


class ProtocolError(Exception):
    """Base protocol error."""


class UnitMismatchError(ProtocolError):
    """The response did not come from the requested unit."""


class DeviceRejectedError(ProtocolError):
    """The device answered '?' or otherwise rejected a command."""


def _to_float(token: str) -> float | None:
    if not _NUM_RE.match(token):
        return None
    try:
        return float(token)
    except ValueError:
        return None


def normalize_gas(value: str) -> str:
    text = (value or "").strip().upper().replace(" ", "")
    return GAS_ALIASES.get(text, text)


def build_poll(unit_id: str) -> str:
    return unit_id.strip().upper()


def round_to_decimals(value: float, decimals: int) -> float:
    """Round half-up to the device's advertised decimal precision."""
    places = max(0, min(8, int(decimals)))
    quant = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(quant, rounding=ROUND_HALF_UP))


def infer_setpoint_decimals(raw: str, setpoint_index: int = 4) -> int:
    """Infer the displayed setpoint precision from the raw data frame."""
    tokens = (raw or "").replace("\r", " ").replace("\n", " ").split()
    index = 1 + max(0, int(setpoint_index))
    if index >= len(tokens):
        return 4
    token = tokens[index].strip()
    match = re.fullmatch(r"[+-]?\d+(?:\.(\d+))?", token)
    if not match:
        return 4
    return max(0, min(8, len(match.group(1) or "")))


def build_setpoint(unit_id: str, value: float, decimals: int = 4) -> str:
    # Keep the wire format aligned with the device's own displayed precision;
    # values entered with more digits are rounded before this function.
    places = max(0, min(8, int(decimals)))
    rounded = round_to_decimals(value, places)
    return f"{unit_id.strip().upper()}S{rounded:.{places}f}"


def build_shut(unit_id: str) -> str:
    return build_setpoint(unit_id, 0.0)


def build_cancel_hold(unit_id: str) -> str:
    return f"{unit_id.strip().upper()}C"


def build_hold_closed(unit_id: str) -> str:
    return f"{unit_id.strip().upper()}HC"


def build_firmware(unit_id: str) -> str:
    return f"{unit_id.strip().upper()}VE"


def build_control_variable(unit_id: str) -> str:
    return f"{unit_id.strip().upper()}LV"


def build_setpoint_query(unit_id: str) -> str:
    return f"{unit_id.strip().upper()}LS"


def build_unit_select(unit_id: str, unit: str) -> str:
    """Change the device engineering units.

    Alicat's advanced (GP) command prefix is two dollar signs: the unit
    mnemonic right after it makes the instrument switch its display and
    answer with a normal data frame in the new units.  The caller must read
    the result back (LS) instead of assuming the change took.
    """
    name = (unit or "").strip().upper()
    if not name:
        raise ProtocolError("单位为空，无法下发")
    return unit_id.strip().upper() + "$$" + name


def build_data_frame_query(unit_id: str) -> str:
    return f"{unit_id.strip().upper()}??D*"


def build_manufacturer(unit_id: str) -> str:
    return f"{unit_id.strip().upper()}??M*"


def parse_frame(line: str, expected_unit: str | None = None,
                setpoint_index: int = 4) -> Frame:
    raw = (line or "").replace("\x00", "").strip()
    if not raw:
        raise ProtocolError("空响应")
    if raw == "?":
        raise DeviceRejectedError("设备返回 ?（命令被拒绝或设备不支持）")

    tokens = raw.replace("\r", " ").replace("\n", " ").split()
    if not tokens:
        raise ProtocolError("空响应")

    unit = tokens[0].strip().upper()
    if expected_unit and unit != expected_unit.strip().upper():
        raise UnitMismatchError(
            f"期望 Unit ID {expected_unit}，收到 {unit}；可能串口/地址配置错误"
        )

    numeric: list[float] = []
    idx = 1
    while idx < len(tokens):
        value = _to_float(tokens[idx])
        if value is None:
            break
        numeric.append(value)
        idx += 1

    if not numeric:
        raise ProtocolError(f"响应中没有数值字段：{raw[:160]}")

    gas = tokens[idx] if idx < len(tokens) else ""
    idx += 1 if gas else 0
    status: list[str] = []
    warnings: list[str] = []
    for token in tokens[idx:]:
        upper = token.strip().upper()
        if upper in STATUS_CODES:
            status.append(upper)
        elif upper:
            warnings.append(f"未知状态码/字段：{token}")

    if len(numeric) < 5:
        warnings.append(
            "数据帧数字字段少于 5 个；可能不是控制器，或数据帧被自定义。"
        )
    if setpoint_index >= len(numeric):
        warnings.append(
            f"setpoint 索引 {setpoint_index} 超出数字字段数 {len(numeric)}；"
            "请在设备设置中检查数据帧格式。"
        )
    return Frame(
        unit_id=unit,
        numeric=numeric,
        gas=gas,
        status=status,
        raw=raw,
        setpoint_index=setpoint_index,
        warnings=warnings,
    )


def format_frame(unit_id: str, pressure: float, temperature: float,
                 volumetric: float, mass: float, setpoint: float,
                 gas: str, status: list[str] | None = None) -> str:
    """Produce a standard MFC data frame for the simulator/tests."""
    parts = [
        unit_id.strip().upper(),
        f"{pressure:+08.2f}",
        f"{temperature:+07.2f}",
        f"{volumetric:+08.3f}",
        f"{mass:+08.3f}",
        f"{setpoint:+09.4f}",
        (gas or "Air").strip() or "Air",
    ]
    parts.extend(status or [])
    return " ".join(parts)


def parse_control_variable(line: str) -> tuple[int | None, str]:
    """Return (numeric loop variable, description) from an LV response."""
    raw = (line or "").strip()
    if raw == "?":
        raise DeviceRejectedError("设备不支持 LV 查询")
    tokens = raw.replace("\r", " ").replace("\n", " ").split()
    for token in reversed(tokens):
        try:
            value = int(float(token))
        except ValueError:
            continue
        return value, CONTROL_VARIABLES.get(value, "unknown")
    raise ProtocolError(f"无法解析 LV 响应：{raw[:160]}")


def parse_setpoint_query(line: str) -> dict[str, Any]:
    """Parse a best-effort LS response.

    The Primer specifies: unit ID, current setpoint, requested setpoint,
    unit number, unit label. Firmware variants may differ, so callers
    should treat missing values as unknown rather than fatal.
    """
    raw = (line or "").strip()
    if raw == "?":
        raise DeviceRejectedError("设备不支持 LS 查询")
    tokens = raw.replace("\r", " ").replace("\n", " ").split()
    numbers: list[float] = []
    labels: list[str] = []
    for token in tokens[1:]:
        value = _to_float(token)
        if value is not None:
            numbers.append(value)
        else:
            labels.append(token)
    return {
        "current": numbers[0] if len(numbers) > 0 else None,
        "requested": numbers[1] if len(numbers) > 1 else None,
        "unit_number": numbers[-1] if len(numbers) > 2 else None,
        "unit_label": labels[-1] if labels else "",
        "raw": raw,
    }


def setpoint_tolerance(device: DeviceConfig, configured: float = 0.0) -> float:
    if configured and configured > 0:
        return float(configured)
    # 0.1% FS is the usual device resolution, with a 0.01 floor.
    return max(0.01, 0.001 * max(device.full_scale, 0.0))


# Firmware may append a short qualifier to the gas code; only these are
# tolerated, so CO never matches CO2 and N2 never matches N2O.
_GAS_SUFFIXES = ("A", "N", "H", "L", "M")


def _gas_equivalent(exp: str, act: str) -> bool:
    if exp == act:
        return True
    longer, shorter = ((act, exp) if len(act) > len(exp) else (exp, act))
    if not longer.startswith(shorter):
        return False
    return longer[len(shorter):] in _GAS_SUFFIXES


def gas_matches(expected: str, actual: str) -> bool:
    """Do the configured and read-back gases describe the same species?

    Prefix matching alone reported CO == CO2 and N2 == N2O, which let a real
    gas mismatch through the apply preflight without any warning.
    """
    exp = normalize_gas(expected)
    act = normalize_gas(actual)
    if not exp:
        return True
    if not act:
        return False
    return _gas_equivalent(exp, act)


def frame_is_critical(frame: Frame) -> bool:
    return bool(frame.critical_status)
