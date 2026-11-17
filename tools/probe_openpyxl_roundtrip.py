
"""What does an openpyxl load+save round-trip actually destroy?"""
import sys, tempfile, zipfile
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
import openpyxl
from openpyxl.chart import BarChart, Reference
from openpyxl.comments import Comment

tmp = Path(tempfile.mkdtemp(prefix="roundtrip_"))
src = tmp / "book.xlsx"
wb = openpyxl.Workbook()
ws = wb.active
ws["A1"] = "flow"; ws["A2"] = 10; ws["A3"] = 20
ws["B1"] = "double"; ws["B2"] = "=A2*2"; ws["B3"] = "=A3*2"
ws["C2"] = "hello"
ws["C2"].comment = Comment("operator note", "lab")
chart = BarChart()
chart.add_data(Reference(ws, min_col=1, min_row=2, max_row=3))
ws.add_chart(chart, "E8")
wb.save(src)

def inventory(path):
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
    return {k: len([n for n in names if k in n.lower()])
            for k in ("chart", "comment")}

print("before:", inventory(src))
wb3 = openpyxl.load_workbook(src, data_only=False)
wb3.active["A2"] = 11
wb3.save(src)
print("after :", inventory(src))
print("data_only B2 after save:", openpyxl.load_workbook(src, data_only=True).active["B2"].value)
print("formula B2 after save  :", openpyxl.load_workbook(src).active["B2"].value)
