
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\dialogs.py')
t = p.read_text(encoding='utf-8')
old = '''            old = self.cfg.devices[row] if row < len(self.cfg.devices) else None
            devices.append(DeviceConfig(
                id=text(0) or (old.id if old else f"dev{row + 1}"),
                label=text(1),
                gas=text(2),
                port_id=text(3),
                unit_id=text(4).upper()[:1],
                unit=text(5).upper(),
                full_scale=float(text(6) or "0"),
                max_setpoint=float(text(7) or "0"),
                pipe_diameter_mm=float(text(8) or "0"),
                gas_check=text(9).lower() in ("是", "yes", "true", "1"),
                role=old.role if old else "unknown",
                notes=old.notes if old else "",
            ))'''
assert old in t, 'collect anchor'
new = '''            row_id = text(0)
            old = next((d for d in self.cfg.devices if d.id == row_id), None)
            if old is not None:
                # This table is a read-only overview; rebuilding a device from
                # its cells silently reset Unit ID, decimals and pipe diameter
                # (and broke the live link) the moment an unrelated setting was
                # saved.  Keep the device as it is.
                devices.append(copy.deepcopy(old))
                continue
            devices.append(DeviceConfig(
                id=row_id or f"dev{row + 1}",
                label=text(1),
                gas=text(2),
                port_id=text(3),
                unit_id=text(4).upper()[:1],
                unit=text(5).upper(),
                full_scale=float(text(6) or "0"),
                max_setpoint=float(text(7) or "0"),
                pipe_diameter_mm=float(text(8) or "0"),
                gas_check=text(9).lower() in ("是", "yes", "true", "1"),
            ))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('settings collect preserves existing devices')
