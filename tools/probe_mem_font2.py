
"""Compare the memory chip's drawn font with a footer label's font."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r171"
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontMetricsF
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

strip = win.status_strip
chip = win.memory_chip
poll = strip.poll_label
chip_font = chip._font()
poll_font = poll.font()
for name, f in (("poll_label", poll_font), ("chip", chip_font), ("chip.self", chip.font())):
    fm = QFontMetricsF(f)
    print(f"{name:10} family={f.family()!r:22} px={f.pixelSize():3} pt={f.pointSizeF():5} "
          f"weight={f.weight():3} height={fm.height():.1f} advance('内存')={fm.horizontalAdvance('内存'):.1f}")
print("source is poll_label:", chip._font_source is poll)

born = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
bar = win.statusBar()
full = win.grab(); ratio = full.width() / max(1, win.width())
top = bar.mapTo(win, bar.rect().topLeft()).y()
crop = full.copy(int(2050 * ratio), int(top * ratio), int(470 * ratio), int(bar.height() * ratio))
crop.save(born + r"\footer-mem-raw.png")
print("crop", crop.width(), crop.height(), "ratio", round(ratio, 2))
