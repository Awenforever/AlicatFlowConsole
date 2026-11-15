
"""Excel write-back protections: lock, backup, formula prompt, audit log."""
import os, shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
import openpyxl
from alicat_console.ui.main_window import MainWindow

tmp = Path(tempfile.mkdtemp(prefix="wback_"))
book = tmp / "工况.xlsx"
wb = openpyxl.Workbook(); ws = wb.active; ws.title = "S"
ws["A1"] = "Run"; ws["B1"] = "sp"; ws["C1"] = "calc"
ws["A2"] = 1; ws["B2"] = 10; ws["C2"] = "=B2*2"
wb.save(book)

class Host:
    _source_is_locked = staticmethod(MainWindow._source_is_locked)
    _backup_source = MainWindow._backup_source
    def __init__(self):
        self._pending_edits = {}
        self.workbook = type("W", (), {"path": str(book)})()
        self.cfg = type("C", (), {"excel": type("E", (), {"path": str(book)})()})()
        self.logs = []
        self._source_expected_mtime = None
        self._source_sync_guard = 0
        self._status_detail = ""
    def _append_log(self, level, msg): self.logs.append((level, msg))
    def _refresh_status(self): pass
    def _source_backup_dir(self):
        return self.home / "excel-backups"

host = Host()
host.home = tmp
host._pending_edits = {("S", 2, "B"): "12"}
# formula in the same row, different column -> not written, so no prompt
print("locked before:", MainWindow._source_is_locked(book))
ok = MainWindow._sync_pending_to_source(host)
print("wrote:", ok)
print("log:", host.logs[-1][1][:80])
value = openpyxl.load_workbook(book)["S"]["B2"].value
print("B2 now:", value, "| C2 formula kept:", openpyxl.load_workbook(book)["S"]["C2"].value)
backups = list((tmp / "excel-backups").glob("*.xlsx"))
print("backup copies:", len(backups))

# now make the target cell itself a formula -> must prompt
host._pending_edits = {("S", 3, "C"): "=B3*2"}
host.logs.clear()
import alicat_console.ui.main_window as mw
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication.instance() or QApplication([])

class FakeBox:
    clickedButton = lambda self: self._copy
    def __init__(self, parent=None):
        self._copy = object()
    def setWindowTitle(self, *a): pass
    def setIcon(self, *a): pass
    def setText(self, *a): self.text = a[0]
    def addButton(self, text, role):
        if text == "写入副本":
            self._copy = text
            return text
        return text
    def setDefaultButton(self, *a): pass
    def exec(self): pass

mw.QMessageBox = FakeBox
ok = MainWindow._sync_pending_to_source(host)
print("after formula prompt, wrote:", ok, "| log:", host.logs[-1][1][:60])
print("copy file exists:", (tmp / "工况.alicat.xlsx").exists())
