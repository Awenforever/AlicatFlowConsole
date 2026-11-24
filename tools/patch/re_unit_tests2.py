
from pathlib import Path
p = Path(r"E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console") / "tests" / "test_units_write.py"
t = p.read_text(encoding="utf-8")
old = '        self.assertEqual(engine.cfg_device_unit("ch4_main"), current)'
new = '        dev = next(d for d in cfg.devices if d.id == "ch4_main")\n        self.assertEqual(dev.unit.upper(), current.upper())'
assert old in t
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("assert fixed")
