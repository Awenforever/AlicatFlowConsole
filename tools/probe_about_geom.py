
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r40"
from PySide6.QtWidgets import QApplication, QLabel
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import AboutDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
d = AboutDialog(); d.show()
for _ in range(5): app.processEvents()
lay = d.layout()
print("dialog", d.width(), d.height(), "count", lay.count())
for i in range(lay.count()):
    item = lay.itemAt(i)
    w = item.widget()
    l = item.layout()
    if w is not None:
        g = w.geometry()
        extra = w.text()[:20] if isinstance(w, QLabel) else type(w).__name__
        print(f"  widget {extra!r:24} y={g.y():3} h={g.height():3} hint={w.sizeHint().height()}")
    elif l is not None:
        g = l.geometry()
        print(f"  layout {type(l).__name__:16} y={g.y():3} h={g.height():3}")
