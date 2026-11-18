
import json
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "config.rig.json"
data = json.loads(p.read_text(encoding="utf-8"))
labels = {
    "ch4_fuel": "MC-L-500-S-CJ-V5-R5-MD8-SPV06-SA · S/N 565229",
    "he_diluent": "MC-2SLPM-D · S/N 66740",
    "air_coflow": "MCR-250SLPM-D · S/N 61953",
}
notes = {
    "ch4_fuel": "铭牌 ??M*：Model MC-L-500-S-CJ-V5-R5-MD8-SPV06-SA,GAS:Ch4,"
                "WP:145,DP:14.5,SW.25；S/N 565229；制造/校准 2026-01-03；"
                "固件 10v23.0-R24；COM12/Unit B/19200；质量流量 0–500 SCCM（2 位小数）",
    "he_diluent": "铭牌 ??D*：Mdl MC-2SLPM-D；S/N 66740；制造 2011-10-26；"
                  "固件 GP07R100；COM13/Unit A/19200；质量流量 0–2.000 SLPM（3 位小数）；"
                  "该固件不响应 VE/LV/LS",
    "air_coflow": "铭牌 ??D*：Mdl MCR-250SLPM-D；S/N 61953；制造 2011-04-14；"
                  "固件 GP07R98；COM13/Unit E/19200；质量流量 0–250.0 SLPM（1 位小数）；"
                  "该固件不响应 VE/LV/LS",
}
for device in data["devices"]:
    device["label"] = labels[device["id"]]
    device["notes"] = notes[device["id"]]
p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("labels now come from the instruments")
for device in data["devices"]:
    print(" ", device["id"], "->", device["label"])
