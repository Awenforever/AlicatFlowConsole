
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """        mini_h = int(round(58 * s))
        top = max(rect.y(), bottom - range_h - mini_h + int(round(4 * s)))"""
new = """        mini_h = int(round(58 * s))
        # Stop the dial above the caption band: the old +4 push overlapped it.
        top = max(rect.y(), bottom - range_h - int(round(3 * s)) - mini_h)"""
assert old in text, "mini anchor"
text = text.replace(old, new, 1)

old2 = """        height = int(max(172, min(288, cell * 0.74)))"""
new2 = """        height = int(max(172, min(288 * max(1.0, cell / 300.0), cell * 0.80)))"""
assert old2 in text, "height anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("mini overlap + card height fixed")
