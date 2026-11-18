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
from alicat_console.ui.diagnostics_dialog import DiagnosticsDialog
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
dlg = DiagnosticsDialog(cfg, None, [], read_only=True)
dlg.resize(1180, 720)
dlg.show()
app.processEvents()
print('panel visible before:', dlg.link_panel.isVisible())
dlg._start_link_check()
app.processEvents()
print('panel visible after start:', dlg.link_panel.isVisible())
print('panel text:', dlg.link_panel.toPlainText()[:40])
for _ in range(120):
    app.processEvents()
    import time as _t; _t.sleep(0.1)
    if not dlg.link_btn.isEnabled():
        continue
    break
app.processEvents()
print('button restored:', dlg.link_btn.isEnabled())
print('report head:', dlg.link_panel.toPlainText().splitlines()[:2])
out = Path("docs/screens/t22-link-result.png")
print('saved=', dlg.grab().save(str(out)))
