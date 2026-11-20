
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        for device in self._devices:
            snap = self._last_snapshots.get(device.id)
            if snap is None:
                continue
            setpoint = getattr(snap, "setpoint", None)
            flow = getattr(snap, "mass_flow", None)
            threshold = max(1e-9, 0.005 * float(device.full_scale or 0.0))
            if (setpoint is not None and abs(float(setpoint)) > 1e-9) or \\
                    (flow is not None and abs(float(flow)) > threshold):
                return (f"{device.label}: 设定 {setpoint if setpoint is not None else '—'}"
                        f" / 实测 {flow if flow is not None else '—'} {device.unit}")
        return ""'''
assert old in t, 'reason anchor'
new = '''        for device in self._devices:
            snap = self._last_snapshots.get(device.id)
            if snap is None:
                continue
            # Only a commanded (non-zero) setpoint blocks a rebinding.  The
            # measured value sits in the noise floor even at rest, so it must
            # not lock the columns.
            setpoint = getattr(snap, "setpoint", None)
            if setpoint is not None and abs(float(setpoint)) > 1e-9:
                return f"{device.label}: 设定 {setpoint:g} {device.unit}"
        return ""'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('only the setpoint blocks a rebinding')
