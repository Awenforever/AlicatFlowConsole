
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\bus.py')
t = p.read_text(encoding='utf-8')
old = '''        line = t.transact(build_poll(device.unit_id), retries=0)
        try:
            return parse_frame(line, device.unit_id, device.setpoint_index)
        except (UnitMismatchError, ProtocolError):
            # A device that answered is alive; the answer itself was damaged
            # (a cheap USB bridge can drop or insert a byte).  One more read
            # costs a few milliseconds and keeps a healthy meter from being
            # declared offline.
            line = t.transact(build_poll(device.unit_id), retries=0)
            return parse_frame(line, device.unit_id, device.setpoint_index)'''
assert old in t, 'poll anchor'
new = '''        last_exc: Exception | None = None
        for _ in range(3):
            line = t.transact(build_poll(device.unit_id), retries=0)
            try:
                return parse_frame(line, device.unit_id, device.setpoint_index)
            except (UnitMismatchError, ProtocolError) as exc:
                # A device that answered is alive; the answer itself was
                # damaged (a cheap USB bridge can drop, insert or flip a byte).
                # Two more reads cost a few milliseconds and keep a healthy
                # meter from being declared offline or, worse, from reporting a
                # gas that is actually a mangled frame.
                last_exc = exc
                continue
        raise last_exc if last_exc is not None else TransportError("轮询失败")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('poll tolerates two damaged reads')
