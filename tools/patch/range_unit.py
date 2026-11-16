
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# 1) one source for the full-scale caption: the unit the dial is drawing in
old = """            if self.mini is not None:
                self.mini.set_values(state.actual, state.setpoint,
                                     self.device.full_scale,
                                     self.display_unit(), self._accent,
                                     window)"""
new = """            if self.mini is not None:
                self.mini.set_values(state.actual, state.setpoint,
                                     self.device.full_scale,
                                     self.display_unit(), self._accent,
                                     window)
            self._refresh_range_label()"""
assert old in text, "mini anchor"
text = text.replace(old, new, 1)

# 2) helper: caption follows the dial's unit, lower-case like every other label
old2 = """    def set_unit(self, unit: str) -> None:"""
new2 = """    def _refresh_range_label(self) -> None:
        \"\"\"Full-scale caption uses the same unit (and case) as the dial.\"\"\"
        label = getattr(self, "grid_range", None)
        if label is None:
            return
        if self.device.full_scale <= 0:
            label.setText("")
            return
        unit = self.display_unit() or (self.device.unit or "").lower()
        label.setText(f"{self.device.full_scale:g} {unit}")

    def set_unit(self, unit: str) -> None:"""
assert old2 in text, "set_unit anchor"
text = text.replace(old2, new2, 1)

# 3) set_unit itself uses the same helper (no more upper-case caption)
old3 = """        grid_range = getattr(self, "grid_range", None)
        if grid_range is not None and self.device.full_scale > 0:
            grid_range.setText(f"{self.device.full_scale:g} {unit}")"""
new3 = """        self._refresh_range_label()"""
assert old3 in text, "grid range anchor"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("range caption follows the dial unit")
