import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.help_dialog import HelpDialog, SECTIONS
dlg = HelpDialog()
dlg.resize(980, 640)
dlg.show()
app.processEvents()
print('sections:', len(SECTIONS), 'entries:', sum(len(v) for _, v in SECTIONS))
print('cards rendered:', dlg.sheet_layout.count())
out = Path("docs/screens/t37-help.png")
print('saved=', dlg.grab().save(str(out)))
dlg.search.setText('EEPROM')
app.processEvents()
print('after search cards:', dlg.sheet_layout.count())
out2 = Path("docs/screens/t37-help-search.png")
print('saved=', dlg.grab().save(str(out2)))