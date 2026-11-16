
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        # The nameplate capacity belongs to the configured unit, so that is
        # what the caption follows; the dial borrows the readback unit for the
        # live number, which is a different question.
        unit = normalize_unit(self.device.unit or "") or self.display_unit()
        # Lower case like every other unit label on the card.
        label.setText(f"{self.device.full_scale:g} {str(unit).lower()}")"""
new = """        # One unit per card: the caption speaks whatever the dial and the list
        # row speak, so "0.026 slpm" can never sit above "0.25 sccm".
        unit = self.display_unit() or normalize_unit(self.device.unit or "")
        label.setText(f"{self.device.full_scale:g} {str(unit).lower()}")"""
assert old in text, "range unit anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("range caption uses display_unit")
