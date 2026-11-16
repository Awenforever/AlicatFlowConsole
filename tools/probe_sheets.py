
import sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
import openpyxl
p = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx"
wb = openpyxl.load_workbook(p, data_only=True)
print("sheets:", wb.sheetnames[:8], "count", len(wb.sheetnames))
ws = wb[wb.sheetnames[0]]
print("dims:", ws.max_row, ws.max_column)
for r in range(1, 5):
    print(" row", r, [ws.cell(r, c).value for c in range(1, min(9, ws.max_column + 1))])
