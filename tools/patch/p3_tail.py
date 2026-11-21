
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'daemon.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:60]
    t = t.replace(old, new, 1)


sub('        "tare_device", "scan", "set_read_only", "last_write_note",\n        "stream",',
    '        "tare_device", "scan", "set_read_only", "last_write_note",\n        "stream", "tail",')

sub('''        try:
            with self._engine_lock:
                attribute = getattr(self.engine, name)''',
    '''        if name == "tail":
            device_id = args[0] if args else ""
            seconds = args[1] if len(args) > 1 else None
            return {"ok": True,
                    "result": self.stream.tail(device_id, seconds)}
        if name == "stream":
            return {"ok": True, "result": self.stream}
        try:
            with self._engine_lock:
                attribute = getattr(self.engine, name)''')
p.write_text(t, encoding='utf-8')
print('tail dispatch added')
