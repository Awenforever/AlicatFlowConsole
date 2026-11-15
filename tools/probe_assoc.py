
"""Real (non-demo) config with stale columns must read as 未关联."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r27"
from PySide6.QtWidgets import QApplication, QComboBox
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import DeviceConfigDialog, SettingsDialog

app = QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
cfg = load_config(None)
# stale columns, no user association
for m in cfg.excel.mappings:
    m.associated = False
    m.auto_associated = False
    m.column = m.column or "H"
cols = [("H", "CH4 MFC (sccm)"), ("I", "C2H4 MFC (sccm)"),
        ("J", "稀释剂 MFC (slpm)"), ("K", "co-flow")]

dev = cfg.devices[0]
mapping = next(m for m in cfg.excel.mappings if m.device_id == dev.id)
dlg = DeviceConfigDialog(cfg, dev, mapping, cols, None)
dlg.show(); app.processEvents()
print("device dialog 来源列:", repr(dlg.source_combo.currentText()),
      "| index", dlg.source_combo.currentIndex())

s = SettingsDialog(cfg, cols, None, snapshot_for=lambda _i: None)
s.show(); app.processEvents()
combos = s.mapping_table.findChildren(QComboBox)
print("settings mapping combos:", [c.currentText() for c in combos])

# now mark one as associated by the operator
mapping.associated = True
dlg2 = DeviceConfigDialog(cfg, dev, mapping, cols, None)
dlg2.show(); app.processEvents()
print("after association:", repr(dlg2.source_combo.currentText()))

# demo-style auto association
mapping.associated = True
mapping.auto_associated = True
dlg3 = DeviceConfigDialog(cfg, dev, mapping, cols, None)
dlg3.show(); app.processEvents()
print("demo auto:", repr(dlg3.source_combo.currentText()))
