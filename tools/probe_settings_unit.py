import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.dialogs import SettingsDialog
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
print('config has field:', hasattr(cfg, 'ui_pressure_unit'), getattr(cfg, 'ui_pressure_unit', 'MISSING'))
dlg = SettingsDialog(cfg)
dlg.show()
app.processEvents()
combo = dlg.pressure_unit
print('combo items:', [combo.itemData(i) for i in range(combo.count())])
combo.setCurrentIndex(combo.findData('kPa'))
collected = dlg._collect()
print('after _collect:', getattr(collected, 'ui_pressure_unit', 'MISSING'))