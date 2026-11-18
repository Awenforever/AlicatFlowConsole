import os, sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtGui import QFontMetrics
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
probe = QLabel('x')
probe.setStyleSheet('font-size:11.8px;')
fm = QFontMetrics(probe.font())
rows = [
    ('温度 18.2 °C', 41), ('绝压 14.81 PSIA', 61), ('流速 0.79 m/s', 50),
    ('温度 102.1 kPa', 55), ('绝压 102.1 kPa', 72),
]
total = 0
for text, _ in rows:
    w = fm.horizontalAdvance(text) + 13 + 4
    total += w
    print(f'  {text!r:22} text+icon = {w}px')
print('  three items + 2x5 spacing =', total + 10, 'px')