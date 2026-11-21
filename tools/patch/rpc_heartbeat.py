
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


# the window talks RPC only; that channel must count as a heartbeat too
sub('alicat_console/daemon.py',
    '''        name = str(request.get("method", ""))
        args = request.get("args") or []''',
    '''        name = str(request.get("method", ""))
        self._client_seen = time.monotonic()
        args = request.get("args") or []''')

sub('alicat_console/daemon.py',
    '''        with self._lock:
            has_client = self._client is not None
            seen = self._client_seen''',
    '''        with self._lock:
            has_client = (self._client is not None
                          or self._rpc_client is not None)
            seen = self._client_seen''')
print('rpc counts as a heartbeat')
