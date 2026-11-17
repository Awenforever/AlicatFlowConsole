
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """                warning = self.supply_monitor.update(
                    device.id, device.full_scale,
                    snap.setpoint, snap.mass_flow, now,
                )"""
new = """                warning = self.supply_monitor.update(
                    device.id, device.full_scale,
                    snap.setpoint, snap.mass_flow, now,
                    pressure=snap.pressure,
                )"""
assert old in text, "supply call anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("main window feeds pressure to the monitor")
