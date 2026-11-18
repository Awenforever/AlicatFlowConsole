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
from alicat_console.ui.main_window import MainWindow
from alicat_console.ui.dialogs import SettingsDialog
from alicat_console.ui.diagnostics_dialog import DiagnosticsDialog
from alicat_console.ui.help_dialog import HelpDialog
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
shots = Path("docs/screens")
results = []
for mode in ('list', 'grid'):
    cfg = load_config(root / "config.rig.json")
    cfg.ui_view_mode = mode
    win = MainWindow(cfg, demo=True)
    win.resize(1360, 760)
    win.show()
    app.processEvents()
    name = f'review-main-{mode}.png'
    ok = win.grab().save(str(shots / name))
    results.append((name, ok, win.toolbar.height(), win.statusBar().height()))
    win.close()
    win.deleteLater()
    app.processEvents()

cfg = load_config(root / "config.rig.json")
settings = SettingsDialog(cfg, snapshot_for=lambda _d: None)
settings.resize(1180, 720)
settings.show()
app.processEvents()
results.append(('review-settings.png', settings.grab().save(str(shots / 'review-settings.png')), 0, 0))
settings.close()

diag = DiagnosticsDialog(cfg, None, [], read_only=True)
diag.resize(1180, 720)
diag.show()
app.processEvents()
results.append(('review-diagnostics.png', diag.grab().save(str(shots / 'review-diagnostics.png')), 0, 0))
diag.close()

helpdlg = HelpDialog()
helpdlg.resize(980, 640)
helpdlg.show()
app.processEvents()
results.append(('review-help.png', helpdlg.grab().save(str(shots / 'review-help.png')), 0, 0))
for row in results:
    print(row)