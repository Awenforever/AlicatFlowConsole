
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QComboBox, QWidget, QVBoxLayout, QLabel

app = QApplication([])
app.setStyle("Fusion")
from alicat_console.ui.fonts import install_chinese_font
install_chinese_font()

def chevron():
    path = Path(os.environ["TEMP"]) / "probe-chevron.png"
    pm = QPixmap(18, 18); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(QColor("#667085"), 1.6); pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen); p.drawPolyline([__import__("PySide6.QtCore", fromlist=["QPointF"]).QPointF(5,7.5),
                                   __import__("PySide6.QtCore", fromlist=["QPointF"]).QPointF(9,11.5),
                                   __import__("PySide6.QtCore", fromlist=["QPointF"]).QPointF(13,7.5)])
    p.end(); pm.save(str(path), "PNG"); return str(path).replace("\\", "/")

CHEV = chevron()
variants = {
  "A_dropdown_arrow": f"""
     QComboBox {{ border:1px solid #D0D5DD; border-radius:7px; padding:0 24px 0 9px; min-height:28px; background:#fff; }}
     QComboBox::drop-down {{ subcontrol-origin:padding; subcontrol-position:center right; width:24px; border:none; background:transparent; }}
     QComboBox::down-arrow {{ image:url({CHEV}); width:11px; height:11px; }}""",
  "B_dropdown_image": f"""
     QComboBox {{ border:1px solid #D0D5DD; border-radius:7px; padding:0 24px 0 9px; min-height:28px; background:#fff; }}
     QComboBox::drop-down {{ subcontrol-origin:padding; subcontrol-position:center right; width:24px; border:none; image:url({CHEV}); }}""",
  "C_no_dropdown": f"""
     QComboBox {{ border:1px solid #D0D5DD; border-radius:7px; padding:0 24px 0 9px; min-height:28px; background:#fff; }}
     QComboBox::drop-down {{ width:0px; border:none; }}
     QComboBox::down-arrow {{ image:none; width:0; height:0; }}""",
}

holder = QWidget(); lay = QVBoxLayout(holder)
combos = []
for name, qss in variants.items():
    lay.addWidget(QLabel(name))
    c = QComboBox(); c.addItems(["bus1", "C2H4 · B", "N2 · C"]); c.setStyleSheet(qss)
    if "C_" in name:
        arrow = QLabel(c); arrow.setPixmap(QPixmap(CHEV)); arrow.setAttribute(Qt.WA_TransparentForMouseEvents)
        arrow.setStyleSheet("background:transparent;"); arrow.resize(18, 18)
        arrow.move(c.width() - 26, 8); c._arrow = arrow
    lay.addWidget(c); combos.append(c)
holder.resize(360, 240); holder.show(); app.processEvents()
for c in combos:
    if hasattr(c, "_arrow"):
        c._arrow.move(c.width() - 26, (c.height() - 18)//2)
app.processEvents()
out = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\combo-variants.png"
holder.grab().save(out)
print("ok")
