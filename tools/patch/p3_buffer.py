
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:60])
    write(path, t.replace(old, new, 1))


sub('alicat_console/daemon.py',
    'from .config import load_config',
    'from .config import load_config\nfrom .stream_buffer import StreamBuffer')

sub('alicat_console/daemon.py',
    '''        self._engine_lock = threading.RLock()
        self.rpc_port = 0''',
    '''        self._engine_lock = threading.RLock()
        self.rpc_port = 0
        self.stream = StreamBuffer(getattr(cfg, "ui_trend_window_s", 60.0))''')

sub('alicat_console/daemon.py',
    '''                    self.engine.poll_all()
                    self._last_state = {''',
    '''                    self.engine.poll_all()
                    for snap in self.engine.snapshot_list():
                        self.stream.append(snap.device_id, snap)
                    self._last_state = {''')

sub('alicat_console/daemon.py',
    '        "tare_device", "scan", "set_read_only", "last_write_note",',
    '        "tare_device", "scan", "set_read_only", "last_write_note",\n        "stream",')

sub('alicat_console/daemon.py',
    '''    def _snapshot_dict(snap: Any) -> dict:'''.replace('    ', ''),
    '''def _snapshot_dict(snap: Any) -> dict:''')
print('stream buffer wired into the daemon')
