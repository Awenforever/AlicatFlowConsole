import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QToolBar, QStyle
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
style = app.style()
for pm, name in ((QStyle.PM_ToolBarItemMargin, 'ItemMargin'),
                 (QStyle.PM_ToolBarFrameWidth, 'FrameWidth'),
                 (QStyle.PM_ToolBarItemSpacing, 'ItemSpacing'),
                 (QStyle.PM_ToolBarHandleExtent, 'HandleExtent')):
    print(f'{name:14} = {style.pixelMetric(pm)}')
tb = QToolBar('t')
tb.setIconSize(__import__('PySide6.QtCore', fromlist=['QSize']).QSize(18, 18))
tb.addAction('打开 Excel')
tb.show()
app.processEvents()
print('toolbar height =', tb.height(), 'hint =', tb.sizeHint().height())
print('layout margins =', tb.layout().contentsMargins())