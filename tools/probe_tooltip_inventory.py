import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtGui import QImage, QPainter, QColor
from alicat_console.config import load_config
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.main_window import MainWindow
from alicat_console.ui.dialogs import SettingsDialog
from alicat_console.ui.diagnostics_dialog import DiagnosticsDialog
from alicat_console.ui.help_dialog import HelpDialog
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
win = MainWindow(cfg, demo=True)
win.resize(1360, 760)
win.show()
app.processEvents()
dialogs = [
    ('settings', SettingsDialog(cfg)),
    ('diagnostics', DiagnosticsDialog(cfg, None, [], read_only=True)),
    ('help', HelpDialog()),
]
entries = []
for label, widget in [('main', win)] + dialogs:
    for child in widget.findChildren(QWidget):
        text = child.toolTip()
        if text:
            entries.append((label, child.__class__.__name__, text))
print('tooltip count:', len(entries))
uniq = {}
for group, cls, text in entries:
    uniq.setdefault(text, (group, cls))
print('unique texts:', len(uniq))
for text, (group, cls) in list(uniq.items())[:12]:
    print(' -', group, cls, repr(text[:50]))