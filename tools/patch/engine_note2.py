
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\engine.py')
t = p.read_text(encoding='utf-8')
old = '''        msg = f"{device.label}: 手动设定 {target:.{device.decimals}f} {device.unit}{rounded_note}"
        self._log("INFO", msg)
        return True, msg'''
assert old in t, 'success anchor'
new = '''        note = self._take_write_note()
        msg = (f"{device.label}: 手动设定 {target:.{device.decimals}f} "
               f"{device.unit}{rounded_note}"
               + (f"；{note}" if note else ""))
        self._log("INFO", msg)
        return True, msg'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('manual success reports the verification note')
