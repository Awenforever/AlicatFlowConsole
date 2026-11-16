
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# a little more reserved band at the bottom of a list card
old = """        root = QVBoxLayout(self)
        root.setContentsMargins(11, 16, 11, 18)"""
new = """        root = QVBoxLayout(self)
        # 26 px at the bottom: the alert strip needs 18 of them and a few
        # pixels of air underneath keep it off the card edge.
        root.setContentsMargins(11, 16, 11, 26)"""
assert old in text, "list margins anchor"
text = text.replace(old, new, 1)

old2 = """            height = max(14, bottom_pad - 2)"""
new2 = """            height = self._alert_band_height()"""
assert old2 in text, "band height anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("list reserve widened")
