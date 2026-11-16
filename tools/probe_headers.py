
import os, sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r116"
from alicat_console.excel_loader import load_workbook
path = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx"
data = load_workbook(path)
print("sheets:", len(data.sheets))
print("headers per sheet:")
for sheet, headers in list(data.headers.items())[:3]:
    print(" ", sheet, "->", [h for h in headers if h][:8])
print("display_columns:", data.display_columns[:10])
print("conditions:", len(data.conditions))
