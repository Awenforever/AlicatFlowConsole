
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\transport.py')
t = p.read_text(encoding='utf-8')
old = '''                    response = self._read_line(timeout_s)
                    self._log("RX", response)
                    if not response:
                        raise TransportError("空响应")
                    return response'''
assert old in t, 'transact read anchor'
new = '''                    response = self._read_line(timeout_s)
                    self._log("RX", response)
                    if not response:
                        raise TransportError("空响应")
                    repaired, changed = self.resync_line(response, unit)
                    if changed:
                        self._log("RX", f"<re-aligned on {unit}: {repaired}>")
                        self.stray_bytes += 1
                    return repaired'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# counter for diagnostics
old2 = '''        self.last_error: str = ""'''
if old2 in t:
    t = t.replace(old2, '''        self.last_error: str = ""
    # Frames delivered with junk before the unit letter (cheap USB bridges).
    stray_bytes: int = 0''', 1)
    p.write_text(t, encoding='utf-8')
print('transact re-aligns frames')
