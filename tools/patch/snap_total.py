
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "engine.py"
text = p.read_text(encoding="utf-8")
old = """            decimals=infer_setpoint_decimals(
                frame.raw, device.setpoint_index
            ) if frame.raw else (old.decimals if old else device.decimals),
        )"""
new = """            decimals=infer_setpoint_decimals(
                frame.raw, device.setpoint_index
            ) if frame.raw else (old.decimals if old else device.decimals),
            total=frame.total,
            data_table=dict(old.data_table) if old else {},
        )"""
assert old in text, "snap anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("snapshot carries total + table")
