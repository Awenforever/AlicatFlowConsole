
import os, sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r60"
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainterPath, QRegion

app = QApplication([])
w = QWidget(); w.resize(160, 140)
path = QPainterPath(); path.addRoundedRect(0, 0, 160, 140, 10, 10)
region = QRegion(path.toFillPolygon().toPolygon())
print("region empty:", region.isEmpty(), "rects:", len(region.rects()) if hasattr(region, "rects") else "?")
w.setMask(region)
print("mask empty after set:", w.mask().isEmpty())
