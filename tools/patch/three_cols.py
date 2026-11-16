
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """        if self.mode != "grid":
            return 1
        return 2 if self.width() >= 440 else 1"""
new = """        if self.mode != "grid":
            return 1
        # A wider panel gets more columns instead of one huge card: the dial
        # only scales well while the cell stays near its design width.
        if self.width() >= 940:
            return 3
        return 2 if self.width() >= 440 else 1"""
assert old in text, "columns anchor"
text = text.replace(old, new, 1)

old2 = "        scale = max(0.86, min(1.45, cell / 300.0))"
new2 = "        scale = max(0.90, min(1.18, cell / 300.0))"
assert old2 in text, "scale clamp"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("3-column rule + tighter scale clamp")
