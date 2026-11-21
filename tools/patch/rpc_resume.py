
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'daemon.py'
t = p.read_text(encoding='utf-8')
old = '''        name = str(request.get("method", ""))
        self._client_seen = time.monotonic()'''
assert old in t
new = '''        name = str(request.get("method", ""))
        self._client_seen = time.monotonic()
        if self._safe_stopped:
            # A window that can call us again owns the rig again; it also has
            # to be told that the setpoints were zeroed.
            self.resume()'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('rpc call resumes the daemon')
