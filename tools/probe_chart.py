
import sys, tempfile, zipfile
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
import openpyxl
from openpyxl.chart import BarChart, Reference

tmp = Path(tempfile.mkdtemp(prefix="chartcheck_"))
src = tmp / "c.xlsx"
wb = openpyxl.Workbook(); ws = wb.active
for r in range(1, 5):
    ws.cell(r, 1, r * 10); ws.cell(r, 2, r * 20)
chart = BarChart(); chart.title = "flows"
chart.add_data(Reference(ws, min_col=1, max_col=2, min_row=1, max_row=4))
ws.add_chart(chart, "D2")
wb.save(src)

def info(path):
    with zipfile.ZipFile(path) as zf:
        names = [n for n in zf.namelist() if "chart" in n.lower()]
        body = zf.read(names[0]).decode("utf-8", "ignore") if names else ""
    return names, len(body), ("flows" in body)

print("before:", info(src))
wb2 = openpyxl.load_workbook(src)
wb2.active["A1"] = 11
wb2.save(src)
print("after :", info(src))
