
import sys, collections
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from alicat_console.config import default_config
from alicat_console.excel_loader import load_workbook_data
root = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
cfg = default_config()
for m in cfg.excel.mappings:
    m.associated = True
data = load_workbook_data(cfg.excel, root + r"\data\实验工况表.xlsx", cfg.devices)
bad = [c for c in data.conditions if c.errors]
print("bad:", len(bad))
print("by sheet:", collections.Counter(c.sheet for c in bad))
print("sample error:", bad[0].errors if bad else None, "row:", bad[0].source_row if bad else None)
print("sheets seen:", collections.Counter(c.sheet for c in data.conditions))
