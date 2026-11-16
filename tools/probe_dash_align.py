
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r62"
from PySide6.QtWidgets import QApplication, QLabel
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import SettingsDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
d = SettingsDialog(default_config(), [])
d.show(); app.processEvents()
for row in d._dash_rows:
    labels = row.findChildren(QLabel)
    for lab in labels:
        g = lab.geometry()
        fm = lab.fontMetrics()
        text_w = fm.horizontalAdvance(lab.text())
        # where the glyphs actually start for this alignment
        if lab.alignment() & 0x0004:  # AlignHCenter
            start = g.x() + (g.width() - text_w) / 2
        else:
            start = g.x()
        print(f"{lab.text()[:12]!r:16} x={g.x():4} w={g.width():4} "
              f"align={'C' if lab.alignment() & 0x0004 else 'L'} "
              f"textstart={start:.1f} centre={g.x()+g.width()/2:.1f}")
