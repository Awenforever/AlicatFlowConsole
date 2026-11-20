
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\bus.py')
t = p.read_text(encoding='utf-8')

old = '''        try:
            return parse_frame(line, device.unit_id, device.setpoint_index)
        except FrameError:'''
assert old in t
new = '''        try:
            return parse_frame(line, device.unit_id, device.setpoint_index)
        except (UnitMismatchError, ProtocolError):'''
t = t.replace(old, new, 1)

old2 = '''from .errors import ReadOnlyViolation, TransportError'''
assert old2 in t, 'errors import'
new2 = '''from .errors import ReadOnlyViolation, TransportError
from .protocol import ProtocolError, UnitMismatchError'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('retry keyed on mismatch/protocol errors')
