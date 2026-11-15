
"""Multi-sheet workbooks: one column key per sheet, binding stays sheet-scoped."""
import sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from alicat_console.config import default_config
from alicat_console.models import ExcelConfig, MappingConfig
from alicat_console.excel_loader import load_workbook_data

cfg = default_config()
path = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx"

ex = ExcelConfig(path=path)
d = load_workbook_data(ex, devices=cfg.devices)
print("display keys sample:", [k for k, _ in d.display_columns][:3], "... total", len(d.display_columns))
print("has sheet-qualified:", any("!" in k for k, _ in d.display_columns))

ex2 = ExcelConfig(path=path)
ex2.mappings = [MappingConfig(device_id="ch4_main", column="20kPa!H")]
d2 = load_workbook_data(ex2, devices=cfg.devices)
rows_with_target = [c for c in d2.conditions if c.targets.get("ch4_main") is not None]
sheets = {c.sheet for c in rows_with_target}
print("bound 20kPa!H -> rows:", len(d2.conditions),
      "with target:", len(rows_with_target), "sheets:", sheets)
