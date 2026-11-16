
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """    # Height a list card sets aside for its alert strip.  It is part of the
    # card from the start, so an alarm never makes the list jump.
    ALERT_RESERVE = 24"""
new = """    # Height a list card sets aside for its alert strip.  It is part of the
    # card from the start, so an alarm never makes the list jump.  One line of
    # 9.5 px text needs 17; 18 rounds it and costs the list almost nothing.
    ALERT_RESERVE = 18"""
assert old in text, "reserve const"
text = text.replace(old, new, 1)

old2 = """        root = QVBoxLayout(self)
        root.setContentsMargins(11, 16, 11, 18)"""
new2 = """        root = QVBoxLayout(self)
        # 8 px under the reserved strip: enough air to keep it off the card
        # edge without making the row taller than it needs to be.
        root.setContentsMargins(11, 16, 11, 8)"""
assert old2 in text, "list margins"
text = text.replace(old2, new2, 1)

old3 = """        # Hard-coded heights squeezed the readout at 150 % Windows scaling.
        # The old content budget is kept and the alert reserve is added to it,
        # so reserving the band never costs the trend any of its height.
        self._base_height = max(116 + self.ALERT_RESERVE, hint)"""
new3 = """        # Hard-coded heights squeezed the readout at 150 % Windows scaling.
        # The reserve already sits inside the hint, so the card keeps its old
        # budget and only grows by what the strip genuinely needs.
        self._base_height = max(116, hint)"""
assert old3 in text, "base height"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("reserve trimmed to 18, card keeps its budget")
