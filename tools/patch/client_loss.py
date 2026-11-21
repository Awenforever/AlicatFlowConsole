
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
    '        self._safe_stopped = False',
    '        self._safe_stopped = False\n        self._had_client = False')

sub('alicat_console/daemon.py',
    '''    def _watch_client(self) -> None:
        with self._lock:
            has_client = (self._client is not None
                          or self._rpc_client is not None)
            seen = self._client_seen
        if not has_client or self._safe_stopped:
            return
        if time.monotonic() - seen > self.client_timeout_s:
            self.safe_stop(
                f"client silent for {self.client_timeout_s:.0f}s")''',
    '''    def _watch_client(self) -> None:
        with self._lock:
            has_client = (self._client is not None
                          or self._rpc_client is not None)
            seen = self._client_seen
        if has_client:
            self._had_client = True
        if not self._had_client or self._safe_stopped:
            return
        if not has_client:
            # The window died or closed its socket: this is exactly the case
            # the crash policy exists for, and it used to be skipped because
            # "no client" was treated the same as "never had one".
            self.safe_stop("client disconnected")
            return
        if time.monotonic() - seen > self.client_timeout_s:
            self.safe_stop(
                f"client silent for {self.client_timeout_s:.0f}s")''')
print('client loss now triggers the policy')
