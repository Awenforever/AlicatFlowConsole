
import json
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "config.rig.json"
data = json.loads(p.read_text(encoding="utf-8"))
labels = {
    "ch4_fuel": "S/N 565229 · MC-L-500-S-CJ-V5-R5-MD8-SPV06-SA",
    "he_diluent": "S/N 66740 · MC-2SLPM-D",
    "air_coflow": "S/N 61953 · MCR-250SLPM-D",
}
for device in data["devices"]:
    device["label"] = labels[device["id"]]
p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("labels: serial first, model after")
