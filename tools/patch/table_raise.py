
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

p = root / "alicat_console" / "transport.py"
text = p.read_text(encoding="utf-8")
old = """                while len(lines) < max_lines:
                    try:
                        line = self._read_line(timeout_s)
                    except TransportError:
                        break"""
new = """                while len(lines) < max_lines:
                    try:
                        line = self._read_line(timeout_s)
                    except TransportError:
                        # Nothing at all came back: that is a real failure, not
                        # the end of a table.  Only a partial table may stop
                        # quietly.
                        if not lines:
                            raise
                        break"""
assert old in text, "loop anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

p2 = root / "alicat_console" / "bus.py"
t2 = p2.read_text(encoding="utf-8")
old2 = """    def read_data_table(self, device: DeviceConfig,
                        timeout_ms: int = 420) -> list[str]:"""
new2 = """    def read_data_table(self, device: DeviceConfig,
                        timeout_ms: int = 1200) -> list[str]:"""
assert old2 in t2
t2 = t2.replace(old2, new2, 1)
p2.write_text(t2, encoding="utf-8")
print("transact_lines now raises on empty first read")
