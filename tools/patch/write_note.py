
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

p = ROOT / 'alicat_console' / 'bus.py'
t = p.read_text(encoding='utf-8')
old = '''        self.last_error = ""'''
if old not in t:
    old = '''        self.read_only = bool(read_only)'''
    assert old in t, 'bus init anchor'
    t = t.replace(old, old + '''
        # Set when a write reply was damaged but the device confirmed the value
        # on read-back (the write is never resent).
        self.last_write_note = ""''', 1)
else:
    t = t.replace(old, old + '''
        # Set when a write reply was damaged but the device confirmed the value
        # on read-back (the write is never resent).
        self.last_write_note = ""''', 1)
p.write_text(t, encoding='utf-8')

# engine: surface the note once
p = ROOT / 'alicat_console' / 'engine.py'
t = p.read_text(encoding='utf-8')
old2 = '''    def set_read_only(self, flag: bool) -> None:'''
assert old2 in t, 'engine anchor'
new2 = '''    def _take_write_note(self) -> str:
        note = getattr(self.bus, "last_write_note", "") or ""
        if note:
            self.bus.last_write_note = ""
        return note

    def set_read_only(self, flag: bool) -> None:'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('note plumbed')
