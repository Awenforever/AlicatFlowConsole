
"""Cards keep natural height; popup closes on the click that opened it."""
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r20"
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

for height in (572, 760):
    dlg = DeviceConfigDialog(cfg, cfg.devices[0], None, [], None)
    dlg.resize(840, height)
    dlg.show()
    for _ in range(5):
        app.processEvents()
    ident, source, measure = dlg._identity_card, dlg._source_card, dlg._measure_card
    def geom(w):
        g = w.geometry(); return (g.y(), g.height(), g.y() + g.height())
    iy, ih, ib = geom(ident); sy, sh, sb = geom(source); my, mh, mb = geom(measure)
    print(f"h={height}: 身份 {iy}+{ih}={ib} hint={ident.sizeHint().height()} | "
          f"来源 {sy}+{sh}={sb} hint={source.sizeHint().height()} | "
          f"测量 {my}+{mh}={mb} hint={measure.sizeHint().height()} | gap={sy-ib}")
    dlg.grab().save(base + rf"\dlg-tight-{height}.png")
    dlg.close(); dlg.deleteLater(); app.processEvents()

# popup toggle behaviour
dlg = DeviceConfigDialog(cfg, cfg.devices[0], None, [], None)
dlg.show(); app.processEvents()
combo = dlg.role_combo
class FakeEvent:
    def position(self): return type("P", (), {"x": lambda s: 5})()
    def accept(self): pass
combo.mousePressEvent(FakeEvent())
app.processEvents()
print("opened:", combo.view().isVisible())
combo.hidePopup()            # what Qt does on the same press
app.processEvents()
combo.mousePressEvent(FakeEvent())
app.processEvents()
print("re-opened immediately after close (should be False):", combo.view().isVisible())
