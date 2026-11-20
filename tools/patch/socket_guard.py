
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\control_port.py')
t = p.read_text(encoding='utf-8')
old = '''    def _drop(self, socket) -> None:
        self._buffers.pop(socket, None)
        socket.deleteLater()'''
assert old in t, 'drop anchor'
new = '''    def _drop(self, socket) -> None:
        self._buffers.pop(socket, None)
        try:
            socket.deleteLater()
        except RuntimeError:
            # Qt may already have destroyed the socket when the peer vanished.
            pass'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('socket teardown guarded')
