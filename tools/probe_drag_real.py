
"""Real splitter drag: which frame makes the cards disappear?"""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r104"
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
win._on_view_toggle()
end = time.monotonic() + 0.5
while time.monotonic() < end: app.processEvents()

board = win.card_board
split = win.main_split
print("mode:", board.mode, "cards:", len(board.cards), "board width:", board.width())
print("stack current is board:", win.card_stack.currentWidget() is board)

handle = split.handle(1)
centre = QPoint(handle.width() // 2, handle.height() // 2)
QTest.mousePress(handle, Qt.LeftButton, pos=centre)
problems = []
start_x = handle.mapToGlobal(centre).x()
for step in range(1, 26):
    target_x = start_x - step * 9
    win_x = handle.mapFromGlobal(QPoint(target_x, handle.mapToGlobal(centre).y()))
    QTest.mouseMove(handle, win_x)
    for _ in range(3):
        app.processEvents()
    hidden = [cid for cid, c in board.cards.items()
              if not c.isVisible() or c.width() <= 0 or c.height() <= 0]
    stack_ok = win.card_stack.currentWidget() is board
    if hidden or not stack_ok:
        problems.append((step, board.width(), hidden, stack_ok,
                         win.card_stack.currentWidget().__class__.__name__))
QTest.mouseRelease(handle, Qt.LeftButton, pos=centre)
end = time.monotonic() + 0.4
while time.monotonic() < end: app.processEvents()
print("problems:", len(problems))
for p in problems[:8]:
    print("  step", p)
print("after release: cards", len(board.cards),
      "visible", sum(1 for c in board.cards.values() if c.isVisible()),
      "board", board.width(), board.mode)
