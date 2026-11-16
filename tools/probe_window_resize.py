
"""Window resize across the auto-switch thresholds."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r106"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\data\\实验工况表.xlsx".replace("\\\\", "\\"))
win.resize(1500, 950); win.show()
end = time.monotonic() + 0.8
while time.monotonic() < end: app.processEvents()
print("thresholds: GRID_AUTO", win.GRID_AUTO_WIDTH, "LIST_AUTO", win.LIST_AUTO_WIDTH)
rows = []
for width in list(range(1500, 900, -50)) + [820, 800, 780, 800, 900, 1000]:
    win.resize(width, 950)
    for _ in range(4):
        app.processEvents()
    board = win.card_board
    rows.append((width, win._panel_width(), win.cfg.ui_view_mode, board.mode,
                 len(board.cards),
                 sum(1 for c in board.cards.values() if c.isVisible()),
                 win.card_stack.currentWidget() is board))
for r in rows:
    print("win %4d panel %3d cfg=%s board=%s cards=%d visible=%d cur=%s" % r)
