
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

old = """        name = QLabel(text(1) or device_id)
        name.setObjectName("dashName")"""
new = """        name = QLabel(text(1) or device_id)
        name.setObjectName("dashName")
        # A full nameplate ("MC-L-500-S-CJ-V5-R5-MD8-SPV06-SA · S/N 565229") is
        # longer than the column: let it be clipped instead of widening the
        # whole settings window, and keep the full text in the tooltip.
        name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        name.setToolTip(text(1) or device_id)"""
assert old in text, "name anchor"
text = text.replace(old, new, 1)

if "QSizePolicy" not in text.split("class SettingsDialog")[0]:
    text = text.replace(
        "    QScrollArea,", "    QScrollArea, QSizePolicy,", 1)
p.write_text(text, encoding="utf-8")
print("name cell no longer widens the window")
