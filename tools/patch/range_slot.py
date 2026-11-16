
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """            need = 0
            if getattr(self, "grid_range", None) is not None:
                need = self.grid_range.sizeHint().width() + 6"""
new = """            need = 0
            if getattr(self, "grid_range", None) is not None:
                need = self.grid_range.sizeHint().width() + 16"""
assert old in text
text = text.replace(old, new, 1)
old2 = """                f"font-size:{round(9.5 * s, 1)}px; color:#B0BAC9; padding:0;")"""
new2 = """                f"font-size:{round(8.8 * s, 1)}px; color:#B0BAC9; padding:0;")"""
assert old2 in text
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("range slot widened")
