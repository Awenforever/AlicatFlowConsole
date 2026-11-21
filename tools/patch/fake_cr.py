
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_transport.py')
t = p.read_text(encoding='utf-8')
old = '''        elif response is None:
            self._rx = b""
        else:
            self._rx = response.encode("ascii")'''
assert old in t, 'fake write anchor'
new = '''        elif response is None:
            self._rx = b""
        elif response.endswith("\\r") or response.endswith("\\n"):
            self._rx = response.encode("ascii")
        else:
            # A real Alicat frame always ends with CR; the fake has to as well
            # or the transport would be right to call it a partial frame.
            self._rx = (response + "\\r").encode("ascii")'''
p.write_text(t.replace(old, new, 1), encoding='utf-8')
print('fake serial now terminates frames like the device does')
