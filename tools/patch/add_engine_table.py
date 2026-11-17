
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "engine.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "engine_table_block.py").read_text(encoding="utf-8")
old = '''        setpoint_raw = (info.get("setpoint") or "").strip()
        if setpoint_raw:
            try:
                parsed = parse_setpoint_query(setpoint_raw)
                label = (parsed.get("unit_label") or "").strip()
                if label:
                    snap.unit_label = label
                    if device.unit and label.upper() != device.unit.upper():
                        warnings.append(
                            f"{device.id}: 设备单位显示 {label}，配置为 {device.unit}；"
                            "首次应用前必须核对。"
                        )
            except Exception:
                pass
'''
assert old in text, "setpoint block"
text = text.replace(old, block, 1)
text = text.replace(
    "    build_setpoint,\n    DeviceRejectedError, gas_matches, infer_setpoint_decimals,",
    "    build_setpoint,\n    DeviceRejectedError, gas_matches, infer_setpoint_decimals,\n    parse_data_table,",
    1)
p.write_text(text, encoding="utf-8")
print("engine uses ??D* unit fallback")
