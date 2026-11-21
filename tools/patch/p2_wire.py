
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'engine.py'
t = p.read_text(encoding='utf-8')
old = '''            snap = self._poll_one(device, initial=True, warnings=warnings)
            if snap.online:
                self._read_info(device, warnings)'''
assert old in t, 'connect anchor'
new = '''            snap = self._poll_one(device, initial=True, warnings=warnings)
            if snap.online:
                self._read_info(device, warnings)
                self._apply_auto_dialect(device)'''
p.write_text(t.replace(old, new, 1), encoding='utf-8')
print('auto dialect runs on connect')
