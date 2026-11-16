from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "components.py"
text = p.read_text(encoding="utf-8")
# 1) a hidden pill must not keep its slot
old = "        self.safety_pill.setVisible(read_only)"
new = ("        # A hidden QLabel keeps its stale geometry until the next layout\n"
       "        # pass and kept a 640 px slot, squeezing every other footer label\n"
       "        # (which is why the condition text was clipped).\n"
       "        self.safety_pill.setMaximumWidth(16777215 if read_only else 0)\n"
       "        self.safety_pill.setVisible(read_only)")
assert old in text
text = text.replace(old, new, 1)
# 2) one gap between an icon and its text: the row spacing alone
import re
text = re.sub(r"\n +row\.addSpacing\((?:5|7|8)\)", "", text)
p.write_text(text, encoding="utf-8")
print("spacers removed:", text.count("addSpacing"))