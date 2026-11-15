
"""Generic workbook shapes the audits flagged as broken."""
import sys, tempfile
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
import openpyxl
from alicat_console.models import ExcelConfig, MappingConfig
from alicat_console.config import default_config
from alicat_console.excel_loader import load_workbook_data

tmp = Path(tempfile.mkdtemp(prefix="genkit_"))
def build(rows, name="S"):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = name
    for r in rows: ws.append(r)
    path = tmp / (name + ".xlsx"); wb.save(path); return str(path)

devices = default_config().devices

# P2: a notes row below the header must not steal it
p2 = build([[">>", "Run", "Line 1 SP", "Line 2 SP", "Comment"],
            [1, 1, 10, 20, "ok"],
            [2, 2, 11, 21, "ok"],
            ["note", "a", "b", "c", "d"],
            [3, 4, 12, 22, "ok"]], "p2")
cfg = ExcelConfig(path=p2); cfg.mappings=[MappingConfig(device_id="ch4_main", column="C")]
d = load_workbook_data(cfg, devices=devices)
print("P2 rows:", len(d.conditions), "targets:", [c.targets.get("ch4_main") for c in d.conditions])

# P5: blank setpoints must still yield conditions
p5 = build([["Run", "SP"], [1, 5], [2, None], [3, None], [4, 9]], "p5")
cfg = ExcelConfig(path=p5); cfg.mappings=[MappingConfig(device_id="ch4_main", column="B")]
d = load_workbook_data(cfg, devices=devices)
print("P5 rows:", len(d.conditions), "errors:", sum(len(c.errors) for c in d.conditions))

# P6: no mapping at all — the sheet must still open so columns can be picked
p6 = build([["A", "B", "C"], [1, 2, 3], [4, 5, 6]], "p6")
cfg = ExcelConfig(path=p6)
d = load_workbook_data(cfg, devices=devices)
print("P6 rows:", len(d.conditions), "targets:", d.conditions[0].targets)

# P4: headerless numeric grid keeps every row
p4 = build([[1, 2, 3], [4, 5, 6], [7, 8, 9]], "p4")
cfg = ExcelConfig(path=p4); cfg.mappings=[MappingConfig(device_id="ch4_main", column="A")]
d = load_workbook_data(cfg, devices=devices)
print("P4 rows:", len(d.conditions), "first target:", d.conditions[0].targets)

# P3: deep preamble must still find the header
rows = [["preamble", "x"]] * 40 + [["Run", "SP"], [1, 7], [2, 8]]
p3 = build(rows, "p3")
cfg = ExcelConfig(path=p3); cfg.mappings=[MappingConfig(device_id="ch4_main", column="B")]
d = load_workbook_data(cfg, devices=devices)
print("P3 rows:", len(d.conditions), "targets:", [c.targets.get("ch4_main") for c in d.conditions])
