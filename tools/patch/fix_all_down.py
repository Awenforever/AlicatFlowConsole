
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "engine.py"
text = p.read_text(encoding="utf-8")
old = """            required_ports = {
                d.port for d in self.cfg.devices if d.enabled and d.port
            }"""
new = """            # DeviceConfig carries a port id, not a port name; asking for
            # .port raised AttributeError exactly when every device was down,
            # hiding the real connection error behind a traceback.
            required_ports = {
                d.port_id for d in self.cfg.devices if d.enabled and d.port_id
            }"""
assert old in text, "engine port anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("all-down branch fixed")
