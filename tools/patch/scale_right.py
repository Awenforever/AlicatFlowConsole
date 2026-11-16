
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "grid_right_block.py").read_text(encoding="utf-8")
start = text.index("    def _place_grid_right(self) -> None:")
end = text.index("    def _place_alert_overlay(self) -> None:")
text = text[:start].rstrip("\n") + "\n" + block.lstrip("\n") + "\n" + text[end:]

old = """        if getattr(self, "_right_slot", None) is not None:
            self._right_slot.setFixedWidth(int(round(60 * s)))"""
new = """        if getattr(self, "_right_slot", None) is not None:
            need = 0
            if getattr(self, "grid_range", None) is not None:
                need = self.grid_range.sizeHint().width() + 6
            self._right_slot.setFixedWidth(max(int(round(60 * s)), need))"""
assert old in text, "slot anchor"
text = text.replace(old, new, 1)

old2 = """            self.setpoint_box.input.setStyleSheet("""
new2 = """            self.setpoint_box.input.setStyleSheet("""
assert old2 in text

old3 = """        self.updateGeometry()

    def set_drag_active(self, active: bool) -> None:"""
new3 = """        if getattr(self, "setpoint_box", None) is not None:
            box = self.setpoint_box
            width = max(int(round(48 * s)),
                        box.input.fontMetrics().horizontalAdvance(
                            box.input.text() or "0.000") + 4)
            box.input.setFixedWidth(width)
            box.setFixedWidth(width + 2)
        self.updateGeometry()

    def set_drag_active(self, active: bool) -> None:"""
assert old3 in text, "updateGeometry anchor"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("grid right + setpoint scaled")
