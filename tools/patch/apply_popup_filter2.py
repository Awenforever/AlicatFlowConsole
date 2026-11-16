from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "theme.py"
text = p.read_text(encoding="utf-8")
start = text.index("    class _PopupFilter(QObject):")
end = text.index("    filter_obj = _PopupFilter(app)")
block = (root / "tools" / "patch" / "popup_filter2.py").read_text(encoding="utf-8")
text = text[:start] + block + text[end:]
text = text.replace("    from PySide6.QtWidgets import QComboBox, QMenu",
                    "    from PySide6.QtWidgets import QAbstractItemView, QComboBox, QMenu", 1)
text = text.replace("    from PySide6.QtCore import QEvent, QObject, Qt",
                    "    from PySide6.QtCore import QEvent, QObject, Qt, QTimer", 1)
p.write_text(text, encoding="utf-8")
print("popup filter replaced")