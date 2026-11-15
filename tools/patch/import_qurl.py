
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")
if "QUrl" not in text.split("class AboutDialog")[0]:
    old = "from PySide6.QtCore import ("
    idx = text.index(old)
    end = text.index(")", idx)
    header = text[idx:end + 1]
    if "QUrl" not in header:
        text = text[:idx] + header.replace("Qt,", "QUrl,\n    Qt,") + text[end + 1:]
        p.write_text(text, encoding="utf-8")
        print("QUrl imported")
    else:
        print("already has QUrl")
else:
    print("QUrl present")
