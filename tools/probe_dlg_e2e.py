
"""End-to-end: the main window opens the new dialog and applies its result."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-dlg4"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow
from alicat_console.ui import dialogs

app = QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
cfg = load_config(None)
w = MainWindow(cfg, demo=True,
               excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
w.resize(1680, 1010)
w.show()
app.processEvents()
print("dialog class used:", dialogs.DeviceConfigDialog.__module__)
# Capture the dialog the window would open, then cancel it.
from PySide6.QtCore import QTimer
captured = {}

def grab_dialog():
    for widget in app.topLevelWidgets():
        if isinstance(widget, dialogs.DeviceConfigDialog) and widget.isVisible():
            captured["dlg"] = widget
            widget.grab().save(
                r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\dlg-from-window.png")
            widget.reject()

QTimer.singleShot(300, grab_dialog)
w.open_device_config(w._devices[0].id)
print("captured:", bool(captured.get("dlg")))
if captured.get("dlg"):
    d = captured["dlg"]
    print("chips:", [b.text() for b in d.device_buttons])
    print("source count:", d.source_combo.count())
