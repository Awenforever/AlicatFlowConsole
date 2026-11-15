
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r37"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import SettingsDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
dlg = SettingsDialog(default_config(), [])
dlg.show(); app.processEvents()
for name in ("port_table", "port_candidates"):
    t = getattr(dlg, name)
    hdr = t.horizontalHeader().sizeHint().height()
    print(name, "rows:", t.rowCount(), "height:", t.height(),
          "hdr:", hdr, "frame:", t.frameWidth(),
          "rowHeight0:", t.rowHeight(0), "sHintRow0:", t.sizeHintForRow(0),
          "vheader default:", t.verticalHeader().defaultSectionSize(),
          "hscroll:", t.horizontalScrollBar().isVisible())
