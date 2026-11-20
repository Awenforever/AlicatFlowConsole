
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# 1. units: conversion + declared-unit parsing
p = ROOT / 'alicat_console' / 'units.py'
t = p.read_text(encoding='utf-8')
old = '''def same_unit(a, b):'''
assert old in t, 'units anchor'
new = '''def convert_flow(value, source, target):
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
    for match in re.finditer(r"[（(\\[\\s]([A-Za-z]{2,6})[)）\\]\\s]", source):
        token = normalize_unit(match.group(1))
        if token in FLOW_TO_SCCM:
            return token
    for token in re.findall(r"[A-Za-z]{2,6}", source):
        upper = normalize_unit(token)
        if upper in FLOW_TO_SCCM:
            return upper
    return ""


def same_unit(a, b):'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# 2. mapping remembers the declared unit
p = ROOT / 'alicat_console' / 'models.py'
t = p.read_text(encoding='utf-8')
old = '''    header: str = ""
    scale: float = 1.0'''
assert old in t, 'mapping anchor'
new = '''    header: str = ""
    # Unit the Excel column is written in; empty means "already device units".
    unit: str = ""
    scale: float = 1.0'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# 3. bus: hard range guard, independent of any Excel check
p = ROOT / 'alicat_console' / 'bus.py'
t = p.read_text(encoding='utf-8')
old = '''    def set_setpoint(self, device: DeviceConfig, value: float) -> Frame:
        self._check_write()
        t = self._transport(device)'''
assert old in t, 'bus guard anchor'
new = '''    def _guard_setpoint(self, device: DeviceConfig, value: float) -> None:
        """Refuse a value the device cannot physically take.

        This is the last gate before bytes leave the process and it knows
        nothing about Excel, mappings or unit declarations: whatever the
        caller believes, the number sent must sit inside the meter's own range.
        """
        import math

        full_scale = float(device.full_scale or 0.0)
        max_setpoint = float(device.max_setpoint or 0.0)
        limit = min(full_scale, max_setpoint) if max_setpoint > 0 else full_scale
        if full_scale <= 0 or limit <= 0:
            raise TransportError(
                f"{device.label}: 满量程/最大设定未确认（{full_scale}, "
                f"{max_setpoint}），拒绝写入")
        if not math.isfinite(value) or value < 0:
            raise TransportError(
                f"{device.label}: 设定值 {value!r} 不是非负有限数，拒绝写入")
        if value > limit + 1e-9:
            raise TransportError(
                f"{device.label}: 设定值 {value:g} 超出 0–{limit:g} "
                f"{device.unit}，拒绝写入")

    def set_setpoint(self, device: DeviceConfig, value: float) -> Frame:
        self._check_write()
        self._guard_setpoint(device, float(value))
        t = self._transport(device)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('guard and conversion helpers installed')
