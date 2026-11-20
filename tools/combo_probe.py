import os, sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from alicat_console.ui.device_dialog import FlatCombo
c = FlatCombo()
for L in "ABCDEFGHIJ": c.addItem(L, L)
print("start:", c.currentIndex(), c.currentText(), repr(c.currentData()))
c.setCurrentText("B")
print("after setCurrentText(B):", c.currentIndex(), c.currentText(), repr(c.currentData()))
c.setCurrentIndex(c.findData("C"))
print("after setCurrentIndex(findData(C)):", c.currentIndex(), c.currentText(), repr(c.currentData()))
c.setCurrentText("A")
print("after setCurrentText(A):", c.currentIndex(), c.currentText(), repr(c.currentData()))
