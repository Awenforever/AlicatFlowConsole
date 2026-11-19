"""How much of the remaining mismatch is integer font rounding?"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

print("design 17 px type rendered at two tile scales:")
for design_px in (17, 11, 9.5, 15.5, 10):
    row = []
    for scale in (0.8, 1.2, 1.5333):
        got = round(design_px * scale)
        back = got / scale
        row.append(f"s={scale:.3f}: {design_px} -> {got} px -> {back:.2f} design units"
                   f" ({100 * (back - design_px) / design_px:+.1f}%)")
    print("  " + f"design {design_px}:")
    for line in row:
        print("    " + line)
