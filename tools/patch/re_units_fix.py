# -*- coding: utf-8 -*-
"""Wire the FPS unit write and update callers/tests."""
from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

units = ROOT / 'alicat_console' / 'units.py'
u = units.read_text(encoding='utf-8')
if 'ASCII_MASS_UNIT_IDS' not in u:
    u += '''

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
'''
units.write_text(u, encoding='utf-8')

bus = ROOT / 'alicat_console' / 'bus.py'
b = bus.read_text(encoding='utf-8')
b = b.replace('build_unit_select,', 'build_default_unit,', 1)
old = '''        self._check_write()
        t = self._transport(device)
        return t.transact(build_unit_select(device.unit_id, unit))'''
new = '''        self._check_write()
        from .units import fps_target

        group, code = fps_target(unit)
        t = self._transport(device)
        return t.transact(build_default_unit(device.unit_id, group, code))'''
assert old in b, 'set_units block not found'
b = b.replace(old, new, 1)
bus.write_text(b, encoding='utf-8')

sim = ROOT / 'alicat_console' / 'simulator.py'
s = sim.read_text(encoding='utf-8')
s = s.replace('build_unit_select,', 'build_default_unit,', 1)
old2 = '''        self._check_write()
        with self._lock:
            fake = self.devices[device.id]
            return fake.command(build_unit_select(device.unit_id, unit))'''
new2 = '''        self._check_write()
        from .units import fps_target

        group, code = fps_target(unit)
        with self._lock:
            fake = self.devices[device.id]
            return fake.command(build_default_unit(device.unit_id, group, code))'''
assert old2 in s, 'simulator set_units block not found'
s = s.replace(old2, new2, 1)
old3 = '''        if upper.startswith("$$"):
            # Advanced (GP) commands: units can be switched, gas cannot.
            target = rest[2:].strip().upper()
            if target in FLOW_UNITS:
                self.unit_label = target
                return self._frame()
            if target.startswith("GAS"):'''
new3 = '''        if upper.startswith("FPS 1 0 0 "):
            from .units import ASCII_MASS_UNIT_IDS

            parts = rest.split()
            code = int(parts[-1])
            label = next((k for k, v in ASCII_MASS_UNIT_IDS.items()
                          if v == code), None)
            if label is None:
                raise DeviceRejectedError(f"模拟设备不支持单位编号 {code}")
            self.unit_label = label
            return self._frame()
        if upper.startswith("$$"):
            # Advanced (GP) commands: gas cannot be changed on this firmware.
            target = rest[2:].strip().upper()
            if target.startswith("GAS"):'''
assert old3 in s, 'simulator $$ block not found'
s = s.replace(old3, new3, 1)
sim.write_text(s, encoding='utf-8')
print('units/bus/simulator wired')
