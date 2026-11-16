
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        # The separator is the strip's last item; this holder only adds the
        # matching 8 px before the chip.
        chip_layout.setContentsMargins(8, 0, 14, 0)"""
new = """        # The separator is the strip's last item.  QStatusBar adds 6 px of its
        # own between a widget and a permanent widget, so this holder only
        # contributes the remaining 2 px to make the gap 8 like every other.
        chip_layout.setContentsMargins(2, 0, 14, 0)"""
assert old in text, "chip margin anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("chip margin tuned")
