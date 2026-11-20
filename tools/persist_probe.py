"""First run vs second run: does the window remember itself?"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

HOME = ROOT / "runtime" / ("persist-home-" + time.strftime("%H%M%S"))
HOME.mkdir(parents=True, exist_ok=True)
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(HOME)

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import config_path, load_config, save_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

save_config(load_config(ROOT / "config.rig.json"), config_path())


def open_window(label):
    win = MainWindow(load_config(config_path()), demo=False)
    # The offscreen screen is 800x774; drop the real minimum so a normal
    # window size can be exercised there.
    win.setMinimumSize(400, 300)
    win.show()
    for _ in range(8):
        app.processEvents()
    QTest.qWait(300)
    print(f"{label}: size={win.width()}x{win.height()} pos=({win.x()},{win.y()})"
          f" mode={win.cfg.ui_view_mode} split={win.main_split.sizes()}")
    return win


first = open_window("first  ")
first.resize(760, 700)
first.move(40, 30)
# A real drag marks the ratio as the operator's own; the automatic 52/48
# balance then leaves it alone.
first._note_splitter_drag()
print("before setSizes:", first.main_split.sizes(), "win", first.width())
first.main_split.setSizes([300, 452])
print("after setSizes :", first.main_split.sizes())
first.resize(760, 700)
for _ in range(6):
    app.processEvents()
print("after resize   :", first.main_split.sizes(), "win", first.width())
for _ in range(8):
    app.processEvents()
first._force_close = True
first.close()
for _ in range(6):
    app.processEvents()

saved = load_config(config_path())
print("saved: geometry=", "yes" if saved.ui_window_geometry else "no",
      "split=", "yes" if saved.ui_splitter_state else "no")

second = open_window("second ")
from PySide6.QtCore import QByteArray
state = second.cfg.ui_splitter_state
print("state len:", len(state), "b64 ok:", bool(state))
ok = second.main_split.restoreState(QByteArray.fromBase64(state.encode()))
print("manual restoreState ->", ok, "sizes after:", second.main_split.sizes())
print("size restored:", (second.width(), second.height()) == (760, 700),
      "| split restored:", second.main_split.sizes() == [300, 452],
      "| pos restored:", (second.x(), second.y()) == (40, 30))
second._force_close = True
second.close()
