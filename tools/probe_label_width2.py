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
for size in ('9.5px', '11.8px'):
    probe = QLabel('x')
    probe.setStyleSheet(f'font-size:{size};')
    fm = QFontMetrics(probe.font())
    parts = []
    for text in ('温度 18.2 °C', '绝压 14.81 PSIA', '流速 0.79 m/s'):
        parts.append(fm.horizontalAdvance(text) + 13 + 4)
    print(f'{size}: ' + ' + '.join(str(p) for p in parts) + f' = {sum(parts)}px (+10 spacing = {sum(parts)+10})')