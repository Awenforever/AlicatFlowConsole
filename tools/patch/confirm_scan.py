
import json
from pathlib import Path
p = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\config.rig.json")
data = json.loads(p.read_text(encoding="utf-8"))
data["ui_scan_confirmed"] = True
p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("ui_scan_confirmed set in config.rig.json")
