"""Frozen baseline vs current: same window, same offline config, first card."""
import os
import sys
from pathlib import Path

tree = Path(sys.argv[1])
tag = sys.argv[2]
sys.path.insert(0, str(tree))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-cmp")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
win = MainWindow(load_config(ROOT / "config.rig.json"), demo=False)
win.resize(int(sys.argv[3]) if len(sys.argv) > 3 else 1300, 720)
win.show()
for _ in range(12):
    app.processEvents()
for timer in win.findChildren(QTimer):
    timer.stop()
for _ in range(6):
    app.processEvents()

board = win.card_board
print(f"[{tag}] mode={board.mode} board={board.width()} cols={board._columns()}")
cards = list(board.cards.values())
print(f"[{tag}] cards={len(cards)}")
if cards:
    card = cards[0]
    print(f"[{tag}] card={card.width()}x{card.height()} ratio={card.width() / card.height():.3f}")
    card.update()
    card.grab().save(str(ROOT / "runtime" / f"cmp-{tag}-card.png"))
win.grab().save(str(ROOT / "runtime" / f"cmp-{tag}-window.png"))
print(f"[{tag}] saved")
