
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r128"
from PySide6.QtWidgets import QApplication, QLabel, QWidget
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1500, 950); win.show()
end = time.monotonic() + 1.0
while time.monotonic() < end: app.processEvents()
board = win.card_board
print("mode:", board.mode)
card = next(iter(board.cards.values()))
print("card h:", card.height(), "base:", getattr(card, "_base_height", None),
      "extent:", card._alert_extent)
lay = card.layout()
print("layout margins:", lay.contentsMargins().left(), lay.contentsMargins().top(),
      lay.contentsMargins().right(), lay.contentsMargins().bottom())
for i in range(lay.count()):
    it = lay.itemAt(i)
    w = it.widget()
    g = it.geometry()
    name = type(w).__name__ if w is not None else "layout"
    last = ""
    if w is not None and hasattr(w, "text"):
        try: last = w.text()[:14]
        except Exception: pass
    print(f"  {i:2} {name:12} y={g.y():3} h={g.height():3} bottom={g.y()+g.height():3} {last!r}")
