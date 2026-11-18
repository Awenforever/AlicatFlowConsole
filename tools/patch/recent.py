
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """        state = build_device_view_state(
            self.device, snap, target, supply_warning, self.tolerance_pct,
            settle=phase,
        )"""
new = """        recent = [point.mass for point in (self._trend or ())
                  if point.online and point.mass is not None][-40:]
        state = build_device_view_state(
            self.device, snap, target, supply_warning, self.tolerance_pct,
            settle=phase, recent=recent,
        )"""
assert old in text, "state anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("card passes the recent readings")
