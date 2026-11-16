
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """            box.input.setFixedWidth(width)
            box.setFixedWidth(width + 2)
        self.updateGeometry()"""
new = """            box.input.setFixedWidth(width)
            box.setFixedWidth(width + 2)
        self.updateGeometry()
        # The slot width changes above; re-place the dial and caption once the
        # layout has applied it, so they stay centred on each other.
        QTimer.singleShot(0, self._place_grid_right)"""
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("deferred placement added")
