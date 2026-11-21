
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

old = '''    def _update_connection_pill(self) -> None:
        if self.connected:
            online = sum(1 for s in self._last_snapshots.values() if s.online)
            total = len(self._last_snapshots)'''
assert old in t, 'pill head'
new = '''    def _update_connection_pill(self) -> None:
        online = 0
        total = 0
        if self.connected:
            online = sum(1 for s in self._last_snapshots.values() if s.online)
            total = len(self._last_snapshots)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('online/total initialised before use')
