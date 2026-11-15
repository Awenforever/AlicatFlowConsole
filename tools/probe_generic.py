
import sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from alicat_console.config import load_config
from alicat_console.models import ExcelConfig, MappingConfig
from alicat_console.excel_loader import load_workbook_data

cfg = load_config(None)
path = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx"
generic = ExcelConfig(path=path)          # pure defaults now
generic.mappings = [MappingConfig(device_id="ch4_main", column="H"),
                    MappingConfig(device_id="c2h4_500", column="I")]
data = load_workbook_data(generic, devices=cfg.devices)
print("defaults:", generic.layout, repr(generic.header_token), repr(generic.pressure_column))
print("conditions:", len(data.conditions), "errors:", data.errors[:2])
c = data.conditions[0]
print("first:", c.index, "sequence:", repr(c.sequence), "pressure:", c.pressure_kpa,
      "mixture:", repr(c.mixture), "id:", c.condition_id)
print("targets:", c.targets)
