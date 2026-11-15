
"""Column == association: defaults unbound, choosing binds, clearing unbinds."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r30"
from PySide6.QtWidgets import QApplication
from alicat_console.config import default_config
from alicat_console.models import ExcelConfig, MappingConfig
from alicat_console.excel_loader import load_workbook_data, retarget_conditions
from alicat_console.ui.fonts import install_chinese_font

print("default mappings:",
      [(m.device_id, repr(m.column)) for m in default_config().excel.mappings])
cfg = default_config()
print("no columns -> targets empty:",
      all(not m.column for m in cfg.excel.mappings))

path = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx"
ex = ExcelConfig(path=path)
ex.mappings = [MappingConfig(device_id="ch4_main", column="H")]
data = load_workbook_data(ex, devices=cfg.devices)
print("bound column -> conditions:", len(data.conditions),
      "first targets:", data.conditions[0].targets)
ex.mappings[0].column = ""
retarget_conditions(data.conditions, ex.mappings)
print("cleared column -> targets:", data.conditions[0].targets)
