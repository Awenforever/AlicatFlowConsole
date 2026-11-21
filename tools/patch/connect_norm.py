
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'daemon_client.py'
t = p.read_text(encoding='utf-8')
old = '''    def connect(self, *args, **kwargs):
        result = self._call("connect", *args,
                            timeout=CONNECT_TIMEOUT_S_LONG, **kwargs)
        self._connected = bool(getattr(result, "ok", True))
        return result'''
assert old in t
new = '''    def connect(self, *args, **kwargs):
        result = self._call("connect", *args,
                            timeout=CONNECT_TIMEOUT_S_LONG, **kwargs)
        if not hasattr(result, "connected"):
            # The daemon can answer a second connect with a bare boolean; the
            # window only understands ConnectionResult, so normalise instead
            # of failing the whole worker.
            from .models import ConnectionResult

            ok = bool(result) if isinstance(result, bool) else True
            result = ConnectionResult(ok, "由 alicatd 接管" if ok else "连接失败",
                                      [], [])
        self._connected = bool(result.connected)
        return result'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('daemon connect result normalised')
