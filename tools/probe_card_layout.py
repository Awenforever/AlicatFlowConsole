
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r113"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1700, 940); win.show()
end = time.monotonic() + 0.9
while time.monotonic() < end: app.processEvents()
win.cfg.ui_view_mode_manual = True
win._set_view_mode("grid", adjust_width=False)
end = time.monotonic() + 0.4
while time.monotonic() < end: app.processEvents()
win.main_split.setSizes([800, 830])
end = time.monotonic() + 0.5
while time.monotonic() < end: app.processEvents()
card = next(iter(win.card_board.cards.values()))
print("card", card.width(), card.height(), "s", round(card._ui_scale, 2))
lay = card.layout()
print("contentsMargins", lay.contentsMargins().left(), lay.contentsMargins().bottom(),
      "spacing", lay.spacing(), "hint", lay.sizeHint().height())
for i in range(lay.count()):
    it = lay.itemAt(i)
    w = it.widget()
    if w is not None:
        g = w.geometry()
        print(f"  item{i:2} {type(w).__name__:14} y={g.y():3} h={g.height():3} "
              f"bottom={g.y()+g.height():3}")
    else:
        print(f"  item{i:2} layout/spacer y={it.geometry().y()} h={it.geometry().height()} "
              f"bottom={it.geometry().y()+it.geometry().height()}")
