
import sys, tempfile
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
import openpyxl
from PySide6.QtWidgets import QApplication, QMessageBox
import alicat_console.ui.main_window as mw
from alicat_console.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])
tmp = Path(tempfile.mkdtemp(prefix="formula_"))
book = tmp / "book.xlsx"
wb = openpyxl.Workbook(); ws = wb.active; ws.title = "S"
ws["A1"] = "x"; ws["B1"] = "y"
ws["A2"] = 1; ws["B2"] = "=A2*2"
wb.save(book)

class Btn:
    def __init__(self, text): self.text = text

class FakeBox:
    chosen = "写入副本"
    Icon = QMessageBox.Icon
    ButtonRole = QMessageBox.ButtonRole
    def __init__(self, parent=None): self.buttons = []
    def setWindowTitle(self, *a): pass
    def setIcon(self, *a): pass
    def setText(self, text): self.message = text
    def addButton(self, text, role):
        b = Btn(text); self.buttons.append(b); return b
    def setDefaultButton(self, *a): pass
    def exec(self): pass
    def clickedButton(self):
        return next(b for b in self.buttons if b.text == FakeBox.chosen)

mw.QMessageBox = FakeBox

class Host:
    _source_is_locked = staticmethod(MainWindow._source_is_locked)
    _backup_source = MainWindow._backup_source
    def __init__(self):
        self._pending_edits = {("S", 2, "B"): "7"}
        self.workbook = type("W", (), {"path": str(book)})()
        self.cfg = type("C", (), {"excel": type("E", (), {"path": str(book)})()})()
        self.logs = []; self.home = tmp
        self._source_expected_mtime = None; self._source_sync_guard = 0
        self._status_detail = ""
    def _append_log(self, level, msg): self.logs.append((level, msg))
    def _refresh_status(self): pass
    def _source_backup_dir(self): return self.home / "excel-backups"

host = Host()
print("copy branch ->", MainWindow._sync_pending_to_source(host))
print("copy exists:", (tmp / "book.alicat.xlsx").exists(),
      "| original B2:", openpyxl.load_workbook(book)["S"]["B2"].value)

FakeBox.chosen = "取消"
host._pending_edits = {("S", 2, "B"): "9"}
print("cancel ->", MainWindow._sync_pending_to_source(host), "|", host.logs[-1][1][:40])

FakeBox.chosen = "写入原文件"
host._pending_edits = {("S", 2, "B"): "11"}
print("overwrite ->", MainWindow._sync_pending_to_source(host))
print("original B2 now:", openpyxl.load_workbook(book)["S"]["B2"].value)
print("data_only read after overwrite (cached value lost):",
      openpyxl.load_workbook(book, data_only=True)["S"]["B2"].value)
