"""Flow units: one table, one source of truth.

The unit selector, the sheet-column conversion and the preflight all need the
same list.  Keeping a hardcoded five-item menu in the widget is how SLPM went
missing from the dropdown while the sheet already used it.
"""

from __future__ import annotations

#: Canonical flow units, and how many SCCM one of them is worth.
FLOW_TO_SCCM = {
    "SCCM": 1.0,
    "NCCM": 1.0,
    "CCM": 1.0,
    "MLPM": 1.0,
    "SLPM": 1000.0,
    "NLPM": 1000.0,
    "LPM": 1000.0,
    "SLM": 1000.0,
    "SCMH": 60000.0,
    "CMM": 1000000.0,
}

#: Order shown in the unit menu: small to large.
FLOW_UNITS = (
    "SCCM", "NCCM", "CCM", "MLPM", "SLPM", "NLPM", "LPM", "SLM", "SCMH", "CMM",
)


def normalize_unit(unit):
    return (unit or "").strip().upper()


def conversion_factor(source, target):
    """How many target units one source unit is worth.

    Returns None when either side is not a flow unit we know: the caller must
    then refuse rather than guess a scale.
    """
    a = FLOW_TO_SCCM.get(normalize_unit(source))
    b = FLOW_TO_SCCM.get(normalize_unit(target))
    if not a or not b:
        return None
    return a / b


def convert_flow(value, source, target):
    """Convert a flow value between SCCM/SLPM/SLM-style units."""
    if value is None:
        return None
    factor = conversion_factor(source, target)
    if factor is None:
        return None
    return float(value) * float(factor)


def parse_declared_unit(text: str) -> str:
    """The unit a column header declares, e.g. "CH4 流量 (SLPM)" -> SLPM."""
    import re

    source = str(text or "")
    for match in re.finditer(r"[（(\[\s]([A-Za-z]{2,6})[)）\]\s]", source):
        token = normalize_unit(match.group(1))
        if token in FLOW_TO_SCCM:
            return token
    for token in re.findall(r"[A-Za-z]{2,6}", source):
        upper = normalize_unit(token)
        if upper in FLOW_TO_SCCM:
            return upper
    return ""


def same_unit(a, b):
    return bool(a) and bool(b) and normalize_unit(a) == normalize_unit(b)


# --------------------------------------------------------------------------
# pressure
# --------------------------------------------------------------------------
# Display-only conversion.  The instrument always reports absolute pressure in
# PSIA and every internal rule (supply diagnosis, Re, density) works in PSIA,
# so this never changes what the device is set to.
PSI_TO_KPA = 6.894757293168361
PRESSURE_UNITS = ("PSIA", "kPa")


def normalize_pressure_unit(unit: str) -> str:
    raw = (unit or "").strip().upper().replace(" ", "")
    if raw in ("KPA", "KPAABS", "KPAA"):
        return "kPa"
    return "PSIA"


def convert_pressure(value_psia: float | None, unit: str) -> float | None:
    if value_psia is None:
        return None
    if normalize_pressure_unit(unit) == "kPa":
        return value_psia * PSI_TO_KPA
    return value_psia


def format_pressure(value_psia: float | None, unit: str = "PSIA") -> str:
    """Value plus unit, ready for a label; an em dash when there is none."""
    if value_psia is None:
        return "—"
    target = normalize_pressure_unit(unit)
    converted = convert_pressure(value_psia, target)
    places = 1 if target == "kPa" else 2
    return f"{converted:.{places}f} {target}"


def format_gauge(value_psia: float | None,
                 zero_psia: float | None) -> str:
    """Gauge pressure in kPa against a captured zero, signed.

    The zero is whatever the meter read while the rig was vented at start-up;
    when the chamber is pumped down the result is simply negative.  No attempt
    is made to guess the weather.
    """
    if value_psia is None or zero_psia is None:
        return "—"
    delta_kpa = (value_psia - zero_psia) * PSI_TO_KPA
    if abs(delta_kpa) < 0.05:
        return "0.0 kPa"
    return f"{delta_kpa:+.1f} kPa"

def split_gauge(value_psia: float | None,
                zero_psia: float | None) -> tuple[str, str]:
    """Return (sign, "123.4 kPa") so the sign can hold its own column.

    A gauge reading crosses zero often - vented, pressurised, pumped down -
    and a sign that appears and disappears shifts every digit after it.  The
    caller renders the sign in a fixed-width slot instead.
    """
    if value_psia is None or zero_psia is None:
        return "", "—"
    delta_kpa = (value_psia - zero_psia) * PSI_TO_KPA
    if abs(delta_kpa) < 0.05:
        return "", "0.0 kPa"
    sign = "+" if delta_kpa > 0 else "-"
    return sign, f"{abs(delta_kpa):.1f} kPa"


# Appendix B unit IDs used by the FPS default-unit command (FlowVision
# Measurement.WriteDefaultUnit).  Group numbers follow the statistic group:
# 2 pressure, 5 mass flow.
FPS_GROUP_MASS_FLOW = 5
FPS_GROUP_PRESSURE = 2

ASCII_MASS_UNIT_IDS = {
    'SCCM': 12, 'CCM': 12, 'SLPM': 7, 'SLM': 7, 'LPM': 7,
    'NLPM': 37, 'NCCM': 42, 'CMM': 14, 'SCMH': 13, 'MLPM': 4,
}
ASCII_PRESSURE_UNIT_IDS = {'PSIA': 10, 'KPA': 4}


def fps_target(unit):
    """(group, unit code) for the FPS command, or ValueError."""
    token = normalize_unit(unit)
    if token in ASCII_MASS_UNIT_IDS:
        return FPS_GROUP_MASS_FLOW, ASCII_MASS_UNIT_IDS[token]
    if token in ASCII_PRESSURE_UNIT_IDS:
        return FPS_GROUP_PRESSURE, ASCII_PRESSURE_UNIT_IDS[token]
    raise ValueError(f'没有可用的 FPS 单位编号：{unit!r}')
