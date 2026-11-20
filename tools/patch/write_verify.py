
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\bus.py')
t = p.read_text(encoding='utf-8')
old = '''        if (device.setpoint_mode or "text").strip().lower() == "counts":
            command = build_setpoint_counts(
                device.unit_id, value, device.full_scale,
                device.setpoint_counts or 64000.0)
        else:
            command = build_setpoint(device.unit_id, value, device.decimals)
        line = t.transact(command)
        return parse_frame(line, device.unit_id, device.setpoint_index)'''
assert old in t, 'setpoint anchor'
new = '''        if (device.setpoint_mode or "text").strip().lower() == "counts":
            command = build_setpoint_counts(
                device.unit_id, value, device.full_scale,
                device.setpoint_counts or 64000.0)
        else:
            command = build_setpoint(device.unit_id, value, device.decimals)
        # A setpoint write goes out exactly once.  Retrying it because the
        # reply was damaged would repeat a command the device may already have
        # applied, which is the one thing this rig must never do.
        try:
            line = t.transact(command, retries=0)
            return parse_frame(line, device.unit_id, device.setpoint_index)
        except (ProtocolError, UnitMismatchError, TransportError) as exc:
            # The command may still have landed.  Ask the device what its
            # setpoint is now instead of sending the value a second time.
            frame = parse_frame(
                t.transact(build_poll(device.unit_id), retries=0),
                device.unit_id, device.setpoint_index)
            settled = frame.setpoint
            if settled is not None and abs(float(settled) - float(value)) \\
                    <= max(abs(float(value)) * 0.02, 10 ** -device.decimals):
                self.last_write_note = (
                    f"回包损坏（{exc}），回读设定值 {settled} 已生效，未重发")
                return frame
            raise TransportError(
                f"设定值写入未确认：回读 {settled}，期望 {value}；未重发")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('writes verify instead of resending')
