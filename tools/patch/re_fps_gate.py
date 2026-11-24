# -*- coding: utf-8 -*-
from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

p = ROOT / 'alicat_console' / 'protocol.py'
t = p.read_text(encoding='utf-8')
if 'def supports_fps' not in t:
    t += '''


def supports_fps(firmware: str) -> bool:
    """True when the firmware can write default units with FPS.

    FlowVision gates WriteDefaultUnit on DeviceVersion.Is6VPlus; GP07-style
    firmware strings have no numeric major and therefore no FPS path.
    """
    import re

    match = re.match(r"\\s*(\\d+)v", str(firmware or ""), re.IGNORECASE)
    return bool(match) and int(match.group(1)) >= 6
'''
p.write_text(t, encoding='utf-8')

eng = ROOT / 'alicat_console' / 'engine.py'
e = eng.read_text(encoding='utf-8')
e = e.replace('from .protocol import (', 'from .protocol import (\n    supports_fps,', 1) if 'supports_fps' not in e else e
old = '''        try:
            self.bus.set_units(device, target)
        except Exception as exc:'''
new = '''        try:
            info = self.bus.read_info(device)
            firmware = str(info.get("firmware") or "")
        except Exception:
            firmware = ""
        if not supports_fps(firmware):
            return False, (f"{device.label}: 固件 {firmware or '未知'} 不支持 FPS 单位写入"
                         "（6v+ 才有）；已改由软件换算显示单位")
        try:
            self.bus.set_units(device, target)
        except Exception as exc:'''
assert old in e, 'engine change_units block not found'
e = e.replace(old, new, 1)
eng.write_text(e, encoding='utf-8')
print('fps gate added')
