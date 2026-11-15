
"""Gap and dropdown behaviour after the fixes."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r19"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import DeviceConfigDialog
from alicat_console.ui.theme import install_popup_rounding

app = QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
install_popup_rounding(app)
cfg = load_config(None)
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"

for height in (572, 700):
    dlg = DeviceConfigDialog(cfg, cfg.devices[0], None, [], None)
    dlg.resize(840, height)
    dlg.show()
    for _ in range(4):
        app.processEvents()
    ident, source, measure = dlg._identity_card, dlg._source_card, dlg._measure_card
    gap = source.geometry().top() - (ident.geometry().y() + ident.geometry().height())
    print(f"h={height}: gap={gap}  identity.bottom={ident.geometry().y()+ident.geometry().height()}"
          f"  source.bottom={source.geometry().y()+source.geometry().height()}"
          f"  measure.bottom={measure.geometry().y()+measure.geometry().height()}")
    if height == 700:
        dlg.grab().save(base + r"\dlg-gap-700.png")
    dlg.close(); dlg.deleteLater(); app.processEvents()

dlg = DeviceConfigDialog(cfg, cfg.devices[0], None, [], None)
dlg.show(); app.processEvents()
combo = dlg.role_combo
print("editable:", combo.isEditable(), "lineReadOnly:", combo.lineEdit().isReadOnly())
combo.showPopup()
for _ in range(4): app.processEvents()
print("popup visible after click:", combo.view().isVisible())
combo.mousePressEvent(type("E", (), {"position": lambda s: type("P", (), {"x": lambda s: 5})(), "accept": lambda s: None})())
app.processEvents()
print("popup visible after second click (should be False):", combo.view().isVisible())
print("source combo enabled without workbook:", dlg.source_combo.isEnabled(),
      "| items:", [dlg.source_combo.itemText(i) for i in range(dlg.source_combo.count())][:3])
