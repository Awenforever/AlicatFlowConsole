
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = '''    marker = label.upper().find("S/N")
    if marker >= 0:
        return label[marker:].strip(" ·")
    return label'''
new = '''    marker = label.upper().find("S/N")
    if marker >= 0:
        # "S/N 565229 · <model>": the header keeps only the serial, because the
        # card is narrow and the serial is what tells two units apart.
        serial = label[marker:].split("·")[0].strip()
        return serial or label
    return label'''
assert old in text, "detail anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

p2 = root / "alicat_console" / "ui" / "dialogs.py"
t2 = p2.read_text(encoding="utf-8")
old2 = """        name = QLabel(text(1) or device_id)
        name.setObjectName("dashName")"""
new2 = """        full_name = text(1) or device_id
        # "S/N 565229 · <model>": the column shows the identifying serial and
        # the tooltip keeps the whole nameplate.
        shown_name = full_name.split("·")[0].strip() or full_name
        name = QLabel(shown_name)
        name.setObjectName("dashName")"""
assert old2 in t2, "dash name anchor"
t2 = t2.replace(old2, new2, 1)
t2 = t2.replace('        name.setToolTip(text(1) or device_id)',
                '        name.setToolTip(full_name)', 1)
p2.write_text(t2, encoding="utf-8")
print("header and dashboard show the serial")
