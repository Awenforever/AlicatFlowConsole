
from pathlib import Path
p = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console") / "tests" / "test_unit_scale.py"
t = p.read_text(encoding="utf-8")
old = '''        return DeviceConfig(id="n2", unit_id="C", label="N2", gas="N2",
                            unit=unit, full_scale=250.0, max_setpoint=250.0)'''
new = '''        return DeviceConfig(id="n2", unit_id="C", label="N2", gas="N2",
                            port_id="bus1", unit=unit, full_scale=250.0,
                            max_setpoint=250.0)'''
assert old in t
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("fixture fixed")
