# -*- coding: utf-8 -*-
"""Apply RE-derived protocol corrections (FlowVision 2.2.1 evidence)."""
from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

proto = ROOT / 'alicat_console' / 'protocol.py'
t = proto.read_text(encoding='utf-8')

old = '''def build_unit_select(unit_id: str, unit: str) -> str:
    """Change the device engineering units.

    Alicat's advanced (GP) command prefix is two dollar signs: the unit
    mnemonic right after it makes the instrument switch its display and
    answer with a normal data frame in the new units.  The caller must read
    the result back (LS) instead of assuming the change took.
    """
    name = (unit or "").strip().upper()
    if not name:
        raise ProtocolError("单位为空，无法下发")
    return unit_id.strip().upper() + "$$" + name'''
new = '''def build_default_unit(unit_id: str, group: int, code: int) -> str:
    """Write the device default unit with the FPS command.

    FlowVision 2.2.1 writes default units as ``FPS 1 0 0 <group> <unitID>``
    (Measurement.WriteDefaultUnit).  The earlier ``$$<unit>`` guess was not
    a real command: ``$$`` is followed by a one-letter GP function
    (V/P/T/L/U), never by a unit name.
    """
    if int(group) < 0 or int(code) < 0:
        raise ProtocolError("FPS 组或单位编号不能为负")
    return f"{unit_id.strip().upper()}FPS 1 0 0 {int(group)} {int(code)}"


def build_register_read(unit_id: str, location: int) -> str:
    """Read one device register: ``$$R<n>`` (Registers.Read)."""
    return f"{unit_id.strip().upper()}$$R{int(location)}"


def build_register_write(unit_id: str, location: int, value) -> str:
    """Write one device register: ``$$W<n>=<v>`` (Registers.Write)."""
    return f"{unit_id.strip().upper()}$$W{int(location)}={value}"


def build_totalizer_reset(unit_id: str) -> str:
    """Reset the totalizer: ``$$T`` (Totalizer.Reset)."""
    return unit_id.strip().upper() + "$$T"


def build_pressure_tare(unit_id: str) -> str:
    """Re-zero the pressure sensor: ``$$P`` (Pressure.Tare)."""
    return unit_id.strip().upper() + "$$P"


def build_screen_lock(unit_id: str) -> str:
    """Lock the device screen: ``$$L`` (Screen.Lock)."""
    return unit_id.strip().upper() + "$$L"


def build_screen_unlock(unit_id: str) -> str:
    """Unlock the device screen: ``$$U`` (Screen.Unlock)."""
    return unit_id.strip().upper() + "$$U"'''
assert old in t, 'unit select block not found'
t = t.replace(old, new, 1)

old2 = '''def build_tare(unit_id: str) -> str:
    """Re-zero the flow sensor (GP command ``$$T``).

    This writes the device EEPROM, so it is deliberately NOT part of
    is_read_only_command() and every caller must pass the engine guards.
    """
    return unit_id.strip().upper() + "$$T"'''
new2 = '''def build_tare(unit_id: str) -> str:
    """Re-zero the flow sensor: ``$$V`` (Flow.Tare in FlowVision).

    ``$$T`` is the totalizer reset, not a tare.  This writes the device
    EEPROM, so it is deliberately NOT part of is_read_only_command() and
    every caller must pass the engine guards.
    """
    return unit_id.strip().upper() + "$$V"'''
assert old2 in t, 'tare block not found'
t = t.replace(old2, new2, 1)
proto.write_text(t, encoding='utf-8')
print('protocol corrected')
