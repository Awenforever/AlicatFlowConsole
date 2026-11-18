import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.components import TooltipPopup

TEXTS = [
    '绝压 102.1 kPa\n表压 0.0 kPa',
    '绝压 102.1 kPa\n表压 -82.1 kPa',
    '拖动排序',
    '选择单位',
    '读数 398.7 sccm · 设定 400.0 sccm',
    'S/N 565229 · MC-L-500-S-CJ-V5-R5-MD8-SPV06-SA',
]

holder = QWidget()
holder.setStyleSheet('background:#F5F7FA;')
box = QVBoxLayout(holder)
box.setContentsMargins(12, 12, 12, 12)
box.setSpacing(10)
popups = []
for text in TEXTS:
    popup = TooltipPopup()
    popup.label.setText(text)
    popup.label.setFixedSize(popup._measure(text))
    popup.layout().activate()
    popup.setParent(holder)
    popup.show()
    box.addWidget(popup)
    popups.append((text, popup))
holder.setFixedWidth(420)
holder.show()
app.processEvents()
for text, popup in popups:
    first = text.splitlines()[0]
    print(f'{popup.width():>4}px  {first!r}')
out = Path("docs/screens/tooltips.png")
print('saved=', holder.grab().save(str(out)))