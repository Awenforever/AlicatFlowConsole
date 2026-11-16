
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        self.updateGeometry()
    def set_drag_active(self, active: bool) -> None:"""
new = """        if getattr(self, "setpoint_box", None) is not None:
            box = self.setpoint_box
            width = max(int(round(48 * s)),
                        box.input.fontMetrics().horizontalAdvance(
                            box.input.text() or "0.000") + 4)
            box.input.setFixedWidth(width)
            box.setFixedWidth(width + 2)
        self.updateGeometry()

    def set_drag_active(self, active: bool) -> None:"""
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("setpoint width scaled")
