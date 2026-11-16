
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
                need = self.grid_range.sizeHint().width() + 12
            self._right_slot.setFixedWidth(max(int(round(60 * s)), need))"""
assert old in text, "slot anchor missing"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("place_grid_right scaled + slot widened")
