
"""Memory chip: font matches the footer, right edge 16 px from the window."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r133"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1680, 1010); win.show()
end = time.monotonic() + 1.5
while time.monotonic() < end: app.processEvents()
bar = win.statusBar(); strip = win.status_strip; chip = win.memory_chip

foot_font = strip.poll_label.font()
chip_font = chip._font()
print("footer font px:", foot_font.pixelSize(), foot_font.family())
print("chip   font px:", chip_font.pixelSize(), chip_font.family())
print("same:", (foot_font.pixelSize() == chip_font.pixelSize()
               and foot_font.family() == chip_font.family()))
print("chip w:", chip.width(), "hint:", chip.sizeHint().width())

def right_edge(w):
    return w.mapTo(bar, w.rect().topRight()).x()

chip_right = chip.mapTo(bar, chip.rect().topRight()).x()
bar_w = bar.width()
print("chip right global:", chip_right, "bar width:", bar_w, "gap:", bar_w - chip_right)
icon_left = strip.health_icon.mapTo(bar, strip.health_icon.rect().topLeft()).x()
print("health icon left:", icon_left, "-> symmetric:", abs(icon_left - (bar_w - chip_right)) <= 2)
print("mode label visible:", strip.mode_label.isVisible(), "mode icon:", strip.mode_icon.isVisible())
base = r"E:\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\.vm22".replace("\\\\","\\")
full = win.grab(); ratio = full.width() / max(1, win.width())
top = bar.mapTo(win, bar.rect().topLeft()).y()
crop = full.copy(0, int(top*ratio), full.width(), int(bar.height()*ratio))
crop.save(base + r"\footer-real.png")
