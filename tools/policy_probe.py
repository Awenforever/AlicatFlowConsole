"""Check the column / scale / switch behaviour across panel widths."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-policy")

from PySide6.QtWidgets import QApplication

from alicat_console.ui.main_window import CardBoard, MainWindow

app = QApplication.instance() or QApplication([])
print(f"switch to list above {CardBoard.switch_width():.0f} px,"
      f" back to grid below {MainWindow.GRID_AUTO_WIDTH} px,"
      f" grid floor {CardBoard.grid_min_width():.0f} px")
board = CardBoard(mode="grid")
for width in (480, 560, 700, 900, 1100, 1400):
    board.resize(width, 600)
    cols = board._columns()
    cell = (width - (cols - 1) * CardBoard.GRID_GAP) / cols
    cell = max(CardBoard.GRID_CARD_MIN, min(CardBoard.GRID_CARD_MAX, cell))
    print(f"  panel {width:5}: cols={cols} tile={cell:5.0f}"
          f" scale={cell / CardBoard.DESIGN_W:.2f}"
          f" height={round(cell * CardBoard.DESIGN_H / CardBoard.DESIGN_W)}")
