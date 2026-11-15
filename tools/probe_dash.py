
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r23"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import SettingsDialog

app = QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
cfg = load_config(None)
dlg = SettingsDialog(cfg, [], None, stats_provider=lambda: {})
dlg.show(); app.processEvents()
print("has device_table:", hasattr(dlg, "device_table"))
print("rows:", dlg.device_table.rowCount() if hasattr(dlg, "device_table") else None)
print("dash cards:", len(getattr(dlg, "_dash_cards", [])), "row count:", dlg._dash_row.count())
print("devices page visible:", dlg._devices_page.isVisible())
