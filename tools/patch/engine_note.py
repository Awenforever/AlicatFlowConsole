
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\engine.py')
t = p.read_text(encoding='utf-8')
old = '''    def manual_setpoint(self, device_id: str, value: float) -> tuple[bool, str]:'''
assert old in t, 'engine anchor'
new = '''    def _take_write_note(self) -> str:
        note = getattr(self.bus, "last_write_note", "") or ""
        if note:
            self.bus.last_write_note = ""
        return note

    def manual_setpoint(self, device_id: str, value: float) -> tuple[bool, str]:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('engine note hook added')
