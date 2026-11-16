
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "grid_right_block.py").read_text(encoding="utf-8")
start = text.index("    def _place_grid_right(self) -> None:")
end = text.index("    def _place_alert_overlay(self) -> None:")
text = text[:start].rstrip("\n") + "\n" + block.lstrip("\n") + "\n" + text[end:]

# proportional right slot: 60 at 1.0, 60*s above, so the caption keeps its room
old = """        if getattr(self, "_right_slot", None) is not None:
            need = 0
            if getattr(self, "grid_range", None) is not None:
                need = self.grid_range.sizeHint().width() + 12
            self._right_slot.setFixedWidth(max(int(round(60 * s)), need))"""
new = """        if getattr(self, "_right_slot", None) is not None:
            self._right_slot.setFixedWidth(int(round(60 * s)))"""
assert old in text, "slot anchor"
text = text.replace(old, new, 1)

# card height follows the same scale, so the layout keeps its proportions
old2 = """        height = int(max(172, min(288 * max(1.0, cell / 300.0), cell * 0.80)))"""
new2 = """        height = int(max(172, min(288, cell * 0.74)) if cell <= 300
                   else max(172, round(222 * cell / 300.0)))"""
assert old2 in text, "height anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("layout restored, scale proportional")
