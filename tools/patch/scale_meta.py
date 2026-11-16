
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        if getattr(self, "grid_range", None) is not None:
            self.grid_range.setStyleSheet(
                f"font-size:{round(9.5 * s, 1)}px; color:#B0BAC9; padding:0;")"""
new = """        if getattr(self, "grid_range", None) is not None:
            self.grid_range.setStyleSheet(
                f"font-size:{round(9.5 * s, 1)}px; color:#B0BAC9; padding:0;")
        if getattr(self, "temp_label", None) is not None:
            self.temp_label.setStyleSheet(
                f"font-size:{round(9.5 * s, 1)}px; color:#667085;")
        if getattr(self, "velocity_label", None) is not None:
            self.velocity_label.setStyleSheet(
                f"font-size:{round(9.5 * s, 1)}px; color:#667085;")"""
assert old in text, "range style anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("meta labels scaled")
