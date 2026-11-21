
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'daemon.py'
t = p.read_text(encoding='utf-8')
old = '''            self._note(f"window lost ({reason}); policy keep: devices untouched")
            return'''
assert old in t
new = '''            self._note(f"window lost ({reason}); policy keep: devices untouched")
            # Note it once: the poll loop would otherwise repeat this every
            # 200 ms while the window is away.
            self._had_client = False
            return'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('keep policy logs once')
