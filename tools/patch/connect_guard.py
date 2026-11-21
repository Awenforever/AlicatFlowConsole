
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'worker.py'
t = p.read_text(encoding='utf-8')
old = '''        self._connected = result.connected'''
assert old in t
new = '''        if not hasattr(result, "connected"):
            # A proxy that answered with a bare value must not kill the worker:
            # report what came back instead of raising AttributeError.
            from .models import ConnectionResult as _CR

            self.log.emit("ERROR",
                          f"连接返回类型异常：{type(result).__name__} {result!r}")
            result = _CR(False, f"连接返回类型异常：{type(result).__name__}",
                         [], [])
        self._connected = result.connected'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('worker guards a malformed connect result')
