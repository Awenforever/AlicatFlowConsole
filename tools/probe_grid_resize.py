
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r89"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1400, 900); win.show()
for _ in range(25): app.processEvents()
win._on_view_toggle()          # switch to grid and pin it
for _ in range(10): app.processEvents()

board = win.card_board
print("mode:", board.mode, "cards:", len(board.cards), "width:", board.width())
for width in (620, 560, 500, 470, 450, 440, 430, 445, 500, 560, 620):
    win.main_split.setSizes([1000 - width, width])
    for _ in range(4): app.processEvents()
    sample = []
    for cid, card in list(board.cards.items())[:3]:
        g = card.geometry()
        sample.append((cid[:6], card.isVisible(), g.width(), g.height()))
    print(f"board={board.width():4} cols={board._grid_cols} -> {sample}")
