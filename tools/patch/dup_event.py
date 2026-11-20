
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\worker.py')
t = p.read_text(encoding='utf-8')

old = '''        self._connected = result.connected
        self.session.event(
            "INFO" if result.connected else "ERROR",
            result.message,
        )'''
assert old in t, 'connect event anchor'
new = '''        self._connected = result.connected
        # No session.event here: the engine already logs this message and the
        # window persists engine log lines, so writing it again put every
        # connection line in events.csv twice (12 ms apart).'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('duplicate connect event removed')
