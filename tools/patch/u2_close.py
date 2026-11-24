
from pathlib import Path
p = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console") / "alicat_console" / "session.py"
t = p.read_text(encoding="utf-8")
old = """            for handle in (self._events, self._measurements, self._raw,
                           self._ui, self._apply):"""
new = """            for handle in (self._events, self._measurements, self._raw,
                           self._ui, self._apply, self._summary):"""
assert old in t
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("summary closed with session")
