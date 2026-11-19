import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtGui import QHelpEvent
from PySide6.QtCore import QEvent, QPoint, Qt
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
from alicat_console.ui.main_window import MainWindow
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
win = MainWindow(cfg, demo=True)
win.resize(1360, 760)
win.show()
for _ in range(5):
    app.processEvents()
controller = getattr(app, '_flat_tooltip_controller', None)
print('controller:', type(controller).__name__ if controller else None)

def native_tip_windows():
    out = []
    for widget in QApplication.topLevelWidgets():
        name = type(widget).__name__
        if 'Tip' in name or widget.objectName() == 'qtooltip_label':
            out.append((name, widget.objectName(), widget.isVisible()))
    return out

targets = []
for child in win.findChildren(QWidget):
    if child.toolTip() and child.isVisible():
        targets.append(child)
print('visible widgets with tooltip:', len(targets))
bad = []
for child in targets:
    pos = child.rect().center()
    global_pos = child.mapToGlobal(pos)
    event = QHelpEvent(QEvent.ToolTip, pos, global_pos)
    QApplication.sendEvent(child, event)
    app.processEvents()
    popup = getattr(controller, 'popup', None)
    shown = bool(popup is not None and popup.isVisible())
    tips = native_tip_windows()
    if not shown or tips:
        bad.append((child.__class__.__name__, child.toolTip()[:32], shown, tips))
print('widgets whose hint did NOT come from our popup, or spawned a native tip:', len(bad))
for row in bad[:12]:
    print('  ', row)