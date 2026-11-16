
"""During a resize burst no card may become invisible or zero-sized."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r90"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\data\\实验工况表.xlsx".replace("\\\\", "\\"))
win.resize(1400, 900); win.show()
for _ in range(25): app.processEvents()
win._on_view_toggle()
for _ in range(10): app.processEvents()
board = win.card_board
print("mode:", board.mode, "cards:", len(board.cards))

bad = []
for width in range(700, 380, -12):
    board.resize(width, board.height())
    for _ in range(2):
        app.processEvents()
    for cid, card in board.cards.items():
        if not card.isVisible() or card.width() <= 0 or card.height() <= 0:
            bad.append((width, cid, card.isVisible(), card.width(), card.height()))
    # let the deferred relayout fire mid-way sometimes
    if width % 60 == 0:
        for _ in range(4):
            app.processEvents()
for _ in range(20):
    app.processEvents()
print("frames with a hidden/zero card:", len(bad), bad[:3])
print("final cols:", board._grid_cols, "width:", board.width())
