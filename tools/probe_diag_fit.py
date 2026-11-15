
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r48"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.diagnostics_dialog import DiagnosticsDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
for width, height in ((1180, 720), (900, 600)):
    d = DiagnosticsDialog(default_config(), lambda: [], None, None)
    d.resize(width, height)
    d.show()
    for _ in range(4):
        app.processEvents()
    d.tabs.setCurrentIndex(1)
    for _ in range(6):
        app.processEvents()
    t = d.device_table
    total = sum(t.columnWidth(i) for i in range(t.columnCount()))
    print(f"dialog {d.width()} viewport {t.viewport().width()} sum {total} "
          f"hscroll {t.horizontalScrollBar().isVisible()} "
          f"last {t.columnWidth(t.columnCount()-1)}")
    d.close(); d.deleteLater()
