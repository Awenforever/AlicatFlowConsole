
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# 1) exact minimum that shows 温度/绝压/流速 without clipping
old = """        if self.is_grid:
            self.setMinimumWidth(206)
            self.setMaximumWidth(460)"""
new = """        if self.is_grid:
            # 280 px is what the bottom row needs when it carries all three
            # readings (温度 / 绝压 / 流速): measured 258 px of text+icons plus
            # the card's 22 px of horizontal margins.  Anything narrower clips
            # the units off, which reads as a wrong number.
            self.setMinimumWidth(self.GRID_MIN_WIDTH)
            self.setMaximumWidth(460)"""
assert old in text, "min width anchor"
text = text.replace(old, new, 1)

old2 = "    ALERT_RESERVE = 18"
new2 = ("    ALERT_RESERVE = 18\n"
        "    GRID_MIN_WIDTH = 280")
assert old2 in text
text = text.replace(old2, new2, 1)

# 2) two columns is the floor: a narrow panel must not collapse to one card
old3 = """        if self.width() >= 940:
            return 3
        return 2 if self.width() >= 440 else 1"""
new3 = """        if self.width() >= 940:
            return 3
        # Never one per row: the board stays a board even when the panel is
        # narrow, otherwise a single wide card hides the comparison.
        return 2"""
assert old3 in text, "columns anchor"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("grid min width and two-column floor updated")
