
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\bus.py')
t = p.read_text(encoding='utf-8')
old = '''        line = t.transact(build_poll(device.unit_id), retries=0)
        return parse_frame(line, device.unit_id, device.setpoint_index)'''
assert old in t, 'poll frame anchor'
new = '''        line = t.transact(build_poll(device.unit_id), retries=0)
        try:
            return parse_frame(line, device.unit_id, device.setpoint_index)
        except FrameError:
            # A device that answered is alive; the answer itself was damaged
            # (a cheap USB bridge can drop or insert a byte).  One more read
            # costs a few milliseconds and keeps a healthy meter from being
            # declared offline.
            line = t.transact(build_poll(device.unit_id), retries=0)
            return parse_frame(line, device.unit_id, device.setpoint_index)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('poll retries once on a damaged frame')
