
import sys, tempfile
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
import openpyxl
from alicat_console.ui.main_window import MainWindow

tmp = Path(tempfile.mkdtemp(prefix="lock_"))
book = tmp / "b.xlsx"
wb = openpyxl.Workbook(); wb.active["A1"] = 1; wb.save(book)
print("unlocked:", MainWindow._source_is_locked(book))
lock = tmp / "~$b.xlsx"
lock.write_text("x")
print("with ~$ lock file:", MainWindow._source_is_locked(book))
lock.unlink()
book.chmod(0o444)
print("read-only file:", MainWindow._source_is_locked(book))
