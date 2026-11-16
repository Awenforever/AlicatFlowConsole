
"""Auto view switch (no manual pin): does the flipped-to board have cards?"""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r105"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\data\\实验工况表.xlsx".replace("\\\\", "\\"))
win.resize(1500, 950); win.show(); win.raise_(); win.activateWindow()
end = time.monotonic() + 1.0
while time.monotonic() < end: app.processEvents()
print("manual:", win.cfg.ui_view_mode_manual, "mode:", win.cfg.ui_view_mode,
      "panel width:", win._panel_width())

split = win.main_split
handle = split.handle(1)
centre = QPoint(handle.width() // 2, handle.height() // 2)
QTest.mousePress(handle, Qt.LeftButton, pos=centre)
g0 = handle.mapToGlobal(centre)
report = []
for step in range(1, 30):
    pos = handle.mapFromGlobal(QPoint(g0.x() - step * 10, g0.y()))
    QTest.mouseMove(handle, pos)
    for _ in range(2):
        app.processEvents()
    board = win.card_board
    report.append((step, win._panel_width(), win.cfg.ui_view_mode,
                   board.mode, len(board.cards),
                   sum(1 for c in board.cards.values() if c.isVisible()),
                   win.card_stack.currentWidget() is board))
QTest.mouseRelease(handle, Qt.LeftButton, pos=centre)
end = time.monotonic() + 0.5
while time.monotonic() < end: app.processEvents()
for row in report[::4]:
    print("step %2d width %3d cfg=%s board=%s cards=%d visible=%d current=%s" % row)
print("final:", win._panel_width(), win.cfg.ui_view_mode, win.card_board.mode,
      len(win.card_board.cards),
      sum(1 for c in win.card_board.cards.values() if c.isVisible()))
