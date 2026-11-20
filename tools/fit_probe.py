"""What does the window need so the device panel gets its 608 px floor?"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-fit")

from PySide6.QtWidgets import QApplication, QSplitter

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
win = MainWindow(load_config(ROOT / "config.rig.json"), demo=True)
win.show()
for size in ((1300, 720), (1400, 800), (1600, 900), (1920, 1000)):
    win.resize(*size)
    for _ in range(6):
        app.processEvents()
    from PySide6.QtTest import QTest
    QTest.qWait(400)          # let the debounced panel timer run
    win._check_panel_view_mode()   # and run it directly, to tell wiring from logic
    for _ in range(4):
        app.processEvents()
    for _ in range(6):
        app.processEvents()
    splitter = win.findChild(QSplitter)
    parts = splitter.sizes() if splitter else []
    mins = [w.minimumWidth() for w in (splitter.widget(i) for i in range(splitter.count()))] if splitter else []
    cards = list(win.card_board.cards.values())
    dims = f"{cards[0].width()}x{cards[0].height()}" if cards else "none"
    ratio = (cards[0].width() / cards[0].height()) if cards else 0
    print(f"window {size[0]}x{size[1]}: splitter={parts} panel_min={mins[-1] if mins else '-'}"
          f" board={win.card_board.width()} card={dims} ratio={ratio:.3f}"
          f" mode={win.cfg.ui_view_mode}")
print("window minimum:", win.minimumWidth(), "x", win.minimumHeight())
print("device_scroll min:", getattr(getattr(win, "device_scroll", None), "minimumWidth", lambda: "n/a")())
print("cfg mode:", win.cfg.ui_view_mode, "board mode:", win.card_board.mode)
print("right panel min:", win.right_panel.minimumWidth() if hasattr(win, "right_panel") else "n/a")
