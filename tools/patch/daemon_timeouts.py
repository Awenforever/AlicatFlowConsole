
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


# client: long calls (connect zeroes every gauge for 8 s) need their own budget
sub('alicat_console/daemon_client.py',
    'CALL_TIMEOUT_S = 8.0',
    'CALL_TIMEOUT_S = 20.0\nCONNECT_TIMEOUT_S_LONG = 240.0')

sub('alicat_console/daemon_client.py',
    '''    def _call(self, method: str, *args, **kwargs) -> Any:
        payload = pickle.dumps({"method": method, "args": args,
                                "kwargs": kwargs}, protocol=4)
        sock = self._ensure()''',
    '''    def _call(self, method: str, *args, timeout: float = CALL_TIMEOUT_S,
              **kwargs) -> Any:
        payload = pickle.dumps({"method": method, "args": args,
                                "kwargs": kwargs}, protocol=4)
        sock = self._ensure()
        sock.settimeout(timeout)''')

sub('alicat_console/daemon_client.py',
    '''    def connect(self, *args, **kwargs):
        result = self._call("connect", *args, **kwargs)''',
    '''    def connect(self, *args, **kwargs):
        result = self._call("connect", *args,
                            timeout=CONNECT_TIMEOUT_S_LONG, **kwargs)''')

# daemon: pause the free-running poll while an RPC call owns the engine
sub('alicat_console/daemon.py',
    '        self._engine_lock = threading.RLock()',
    '        self._engine_lock = threading.RLock()\n        self._rpc_busy = False')

sub('alicat_console/daemon.py',
    '''        try:
            with self._engine_lock:
                attribute = getattr(self.engine, name)''',
    '''        try:
            with self._engine_lock:
                self._rpc_busy = True
                attribute = getattr(self.engine, name)''')

sub('alicat_console/daemon.py',
    '''        except Exception as exc:
            return {"ok": False, "error": str(exc),
                    "type": type(exc).__name__}''',
    '''        except Exception as exc:
            return {"ok": False, "error": str(exc),
                    "type": type(exc).__name__}
        finally:
            self._rpc_busy = False''')

sub('alicat_console/daemon.py',
    '''            if now - last_poll >= self.poll_interval_s:''',
    '''            if self._rpc_busy:
                self._stop.wait(0.05)
                continue
            if now - last_poll >= self.poll_interval_s:''')
print('long connect and poll pause fixed')
