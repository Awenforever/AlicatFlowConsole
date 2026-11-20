
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# 1. model: per-device setpoint dialect
p = ROOT / 'alicat_console' / 'models.py'
t = p.read_text(encoding='utf-8')
old = '''    enabled: bool = True'''
assert old in t, 'model anchor'
new = '''    enabled: bool = True
    # How this unit takes a setpoint.  "text" is <unit>S<value> (newer
    # firmware); "counts" is <unit> <integer> scaled to setpoint_counts
    # (the GP07 firmware, and what FlowVision actually sends).
    setpoint_mode: str = "text"
    setpoint_counts: float = 64000.0'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# 2. protocol: the counts builder
p = ROOT / 'alicat_console' / 'protocol.py'
t = p.read_text(encoding='utf-8')
old = '''def build_shut(unit_id: str) -> str:'''
assert old in t, 'protocol anchor'
new = '''def build_setpoint_counts(unit_id: str, value: float, full_scale: float,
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

def build_shut(unit_id: str) -> str:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# 3. bus: choose the dialect
p = ROOT / 'alicat_console' / 'bus.py'
t = p.read_text(encoding='utf-8')
old = '''    def set_setpoint(self, device: DeviceConfig, value: float) -> Frame:
        self._check_write()
        t = self._transport(device)
        line = t.transact(build_setpoint(device.unit_id, value, device.decimals))
        return parse_frame(line, device.unit_id, device.setpoint_index)'''
assert old in t, 'bus setpoint anchor'
new = '''    def set_setpoint(self, device: DeviceConfig, value: float) -> Frame:
        self._check_write()
        t = self._transport(device)
        if (device.setpoint_mode or "text").strip().lower() == "counts":
            command = build_setpoint_counts(
                device.unit_id, value, device.full_scale,
                device.setpoint_counts or 64000.0)
        else:
            command = build_setpoint(device.unit_id, value, device.decimals)
        line = t.transact(command)
        return parse_frame(line, device.unit_id, device.setpoint_index)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('counts setpoint dialect wired')
