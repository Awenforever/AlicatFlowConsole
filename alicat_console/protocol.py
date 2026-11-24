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
# Two numbers glued together by a lost space: "+101.33+025.00".
_GLUED_SIGN = re.compile(r"(?<=[0-9.])(?=[+-][0-9.])")
# A unit id glued to the first number: "A+101.33".
_UNIT_GLUED = re.compile(r"^([A-Za-z])(?=[+-]?[0-9])")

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


class FrameNoiseError(ProtocolError):
    """A frame arrived damaged.

    The line is unusable, but that says nothing about the link: a flaky USB
    bridge flips a byte now and then and the next poll is usually clean.  The
    engine treats this as a retryable condition instead of a dropout, which is
    the difference between "one bad frame" and "the device disappeared".
    """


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


def build_setpoint_counts(unit_id: str, value: float, full_scale: float,
                          counts_full_scale: float = 64000.0) -> str:
    """Old-firmware setpoint: <unit> <integer count>.

    Recovered from FlowVision's serial log: 0.123 slpm on a 2 slpm unit is
    "A 3936", i.e. value / full_scale * 64000, sent with a space and no "S".
    """
    if full_scale <= 0:
        raise ProtocolError("满量程未确认，无法换算设定值刻度")
    counts = int(round(max(0.0, float(value)) / float(full_scale)
                       * float(counts_full_scale)))
    return f"{unit_id.strip().upper()} {counts}"

def build_shut(unit_id: str, mode: str = "text", full_scale: float | None = None) -> str:
    """Zero setpoint in the device own dialect.

    Counts firmware rejects the text form S0.0000; the emergency path must
    speak the same dialect the poll loop measured.
    """
    if (mode or "text").strip().lower() == "counts":
        if not full_scale or full_scale <= 0:
            raise ProtocolError("满量程未确认，无法发送 counts 归零")
        return build_setpoint_counts(unit_id, 0.0, full_scale)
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


def build_default_unit(unit_id: str, group: int, code: int) -> str:
    """Write the device default unit with the FPS command.

    FlowVision 2.2.1 writes default units as ``FPS 1 0 0 <group> <unitID>``
    (Measurement.WriteDefaultUnit).  The earlier ``$$<unit>`` guess was not
    a real command: ``$$`` is followed by a one-letter GP function
    (V/P/T/L/U), never by a unit name.
    """
    if int(group) < 0 or int(code) < 0:
        raise ProtocolError("FPS 组或单位编号不能为负")
    return f"{unit_id.strip().upper()} FPS 1 0 0 {int(group)} {int(code)}"


def build_register_read(unit_id: str, location: int) -> str:
    """Read one device register: ``$$R<n>`` (Registers.Read)."""
    return f"{unit_id.strip().upper()} $$R{int(location)}"


def build_register_write(unit_id: str, location: int, value) -> str:
    """Write one device register: ``$$W<n>=<v>`` (Registers.Write)."""
    return f"{unit_id.strip().upper()} $$W{int(location)}={value}"


def build_totalizer_reset(unit_id: str) -> str:
    """Reset the totalizer: ``$$T`` (Totalizer.Reset)."""
    return unit_id.strip().upper() + " $$T"


def build_pressure_tare(unit_id: str) -> str:
    """Re-zero the pressure sensor: ``$$P`` (Pressure.Tare)."""
    return unit_id.strip().upper() + " $$P"


def build_screen_lock(unit_id: str) -> str:
    """Lock the device screen: ``$$L`` (Screen.Lock)."""
    return unit_id.strip().upper() + " $$L"


def build_screen_unlock(unit_id: str) -> str:
    """Unlock the device screen: ``$$U`` (Screen.Unlock)."""
    return unit_id.strip().upper() + " $$U"


def build_tare(unit_id: str) -> str:
    """Re-zero the flow sensor: ``$$V`` (Flow.Tare in FlowVision).

    ``$$T`` is the totalizer reset, not a tare.  This writes the device
    EEPROM, so it is deliberately NOT part of is_read_only_command() and
    every caller must pass the engine guards.
    """
    return unit_id.strip().upper() + " $$V"


def build_data_frame_query(unit_id: str) -> str:
    return f"{unit_id.strip().upper()}??D*"


def build_manufacturer(unit_id: str) -> str:
    return f"{unit_id.strip().upper()}??M*"


def _resync(raw: str, expected_unit: str | None) -> str:
    """Drop whatever came before the frame we asked for.

    A USB bridge may echo the command, or a second unit on the same RS-485
    bus may answer late.  When we know the unit id, the frame starts at the
    last place where that id appears as a whole token.
    """
    if not expected_unit:
        return raw
    exp = expected_unit.strip().upper()
    if not exp:
        return raw
    pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(exp)}(?![A-Za-z0-9])",
                         re.IGNORECASE)
    hits = [m.start() for m in pattern.finditer(raw)]
    return raw[hits[-1]:].strip() if hits else raw


def parse_frame(line: str, expected_unit: str | None = None,
                setpoint_index: int = 4) -> Frame:
    raw = (line or "").replace("\x00", "").strip()
    if not raw:
        raise ProtocolError("空响应")
    # Line endings are separators between echoed lines, not noise.
    raw = raw.replace("\r", " ").replace("\n", " ").strip()
    raw = _resync(raw, expected_unit)
    # A cheap USB bridge can flip bytes inside a frame.  Anything outside
    # printable ASCII means the line was damaged on the way in.
    if any(not (0x20 <= ord(ch) <= 0x7E) for ch in raw):
        raise FrameNoiseError(f"响应含不可打印字节：{raw[:80]!r}")
    if raw == "?":
        raise DeviceRejectedError("设备返回 ?（命令被拒绝或设备不支持）")

    # Repair the two separator faults that actually happen in the field.
    raw = _GLUED_SIGN.sub(" ", raw)
    match = _UNIT_GLUED.match(raw)
    if match and len(raw) > 1:
        raw = raw[0] + " " + raw[1:]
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
        if value != value or value in (float("inf"), float("-inf")) \
                or abs(value) > 1e7:
            raise FrameNoiseError(f"数值越界，疑似位翻转：{tokens[idx]!r}")
        numeric.append(value)
        idx += 1

    if not numeric:
        raise FrameNoiseError(f"响应中没有可用数值：{raw[:160]}")
    if len(numeric) < 4:
        raise FrameNoiseError(
            f"数值字段过少（{len(numeric)}），疑似帧被截断：{raw[:160]}")

    gas = tokens[idx] if idx < len(tokens) else ""
    if gas and not gas.replace("-", "").isalnum():
        raise FrameNoiseError(f"气体字段损坏：{gas!r}")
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


def parse_stream_frame(line: str, unit_id: str,
                       setpoint_index: int = 4) -> Frame:
    """Parse a streaming frame.

    In streaming mode the unit drops its address prefix, because only one
    device may stream per port; the caller knows which unit it asked.
    """
    raw = (line or "").replace("\x00", "").replace("\r", " ")
    raw = raw.replace("\n", " ").strip()
    if not raw:
        raise ProtocolError("空响应")
    if not raw.split()[0].startswith(("+", "-", ".")) and not raw[:1].isdigit():
        # a prefixed frame means the unit is still answering polls
        raise FrameNoiseError(f"不是流式帧：{raw[:80]!r}")
    return parse_frame(unit_id + " " + raw, unit_id, setpoint_index)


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


def parse_data_table(rows: list[str] | str) -> dict[str, dict[str, str]]:
    """Read a ??D* capability table into {variable name: {unit, min, max}}.

    Two layouts are in the field:
      * new (10v23): "B D05 005 Mass Flow  s decimal  7/2 012 02 SCCM"
        -> index, name, type, width/decimals, two codes, unit
      * old (GP07):  "A D05  Mass  signed  +00.000 +02.000  SLPM"
        -> name, type, min, max, unit
    Both end with the unit token, which is what we actually need: it tells us
    a device's engineering unit even when it cannot answer LS.
    """
    if isinstance(rows, str):
        rows = [rows]
    keywords = {
        "s", "string", "char", "signed", "unsigned", "decimal", "float",
        "double", "int", "integer",
    }
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", row or "")
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        parts = text.split(None, 2)
        if len(parts) < 3 or not parts[1].upper().startswith("D"):
            continue
        body = parts[2].strip()
        if not body:
            continue
        fields = body.split()
        # Skip a leading numeric index (new layout) before the name.
        start = 0
        while start < len(fields) and re.fullmatch(r"\d{2,3}", fields[start]):
            start += 1
        name_fields: list[str] = []
        for field in fields[start:]:
            low = field.lower()
            if (low in keywords
                    or re.fullmatch(r"[+-]?\d+(?:\.\d+)?(?:/\d+)?", field)
                    or re.fullmatch(r"\d+", field)):
                break
            name_fields.append(field)
        name = " ".join(name_fields).lstrip("*").strip()
        if not name or "___" in name:
            continue
        unit = fields[-1]
        # New firmware prints a WIDTH column ("7/2") followed by two codes;
        # those are not a range, so only the old layout has min/max.
        has_width_column = any(re.fullmatch(r"\d+/\d+", f) for f in fields)
        numbers = [] if has_width_column else [
            f for f in fields[-3:-1]
            if re.fullmatch(r"[+-]?\d+(?:\.\d+)?", f)]
        out[name.lower()] = {
            "name": name,
            "unit": unit,
            "min": numbers[0] if len(numbers) > 0 else "",
            "max": numbers[1] if len(numbers) > 1 else "",
            "raw": text,
        }
    return out


def parse_manufacturer(rows: list[str] | str) -> dict[str, str]:
    """Pull model and serial out of a ??M* dump or a ??D* table.

    The two firmware generations place the block differently:
      * 10v23 answers ??M* with M00-M09 ("M04 Model Number ...",
        "M05 Serial Number ...")
      * GP07 only answers ??D*, and the same lines appear as data rows
        ("A M4 Mdl MC-2SLPM-D", "A M5 Serial No.  66740")
    Both are scanned here, so one parser covers either source.
    """
    if isinstance(rows, str):
        rows = [rows]
    out: dict[str, str] = {}
    for row in rows:
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", row or "")
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        match = re.match(r"^(\S+)\s+M0?(\d)\s+(.*)$", text)
        if not match:
            continue
        body = match.group(3).strip()
        low = body.lower()
        if "model" in low or low.startswith("mdl"):
            value = re.sub(r"^(model number|model no\.?|model|mdl)\s*[:：]?\s*",
                           "", body, flags=re.IGNORECASE)
            if value:
                out["model"] = value.strip()
        elif "serial" in low:
            value = re.sub(r"^(serial number|serial no\.?|serial|s/n)\s*[:：]?\s*",
                           "", body, flags=re.IGNORECASE)
            if value:
                out["serial"] = value.strip()
        elif "software" in low or "firmware" in low:
            value = re.sub(r"^(software revision|software|firmware)\s*[:：]?\s*",
                           "", body, flags=re.IGNORECASE)
            if value:
                out["firmware"] = value.strip()
    return out


def data_table_unit(rows: list[str] | str, variable: str = "mass") -> str:
    """Unit of one variable in a ??D* table ("mass" -> SCCM / SLPM / ...)."""
    table = parse_data_table(rows)
    key = variable.strip().lower()
    if key in table:
        return table[key].get("unit", "")
    for name, entry in table.items():
        if name.startswith(key):
            return entry.get("unit", "")
    return ""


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



def supports_fps(firmware: str) -> bool:
    """True when the firmware can write default units with FPS.

    FlowVision gates WriteDefaultUnit on DeviceVersion.Is6VPlus; GP07-style
    firmware strings have no numeric major and therefore no FPS path.
    """
    import re

    match = re.search(r"(\d+)\s*v", str(firmware or ""), re.IGNORECASE)
    return bool(match) and int(match.group(1)) >= 6
