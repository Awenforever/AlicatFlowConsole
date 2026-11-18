from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
t = p.read_text(encoding="utf-8")
old = """        for row, port in enumerate(infos):
            values = (port.get("device", ""), port.get("description", ""),
                      vidpid, port.get("serial_number", ""))
            for column, value in enumerate(values):
                item = _item(value)
                self.port_candidates.setItem(row, column, item)"""
new = """        for row, port in enumerate(infos):
            values = (port.get("device", ""), port.get("description", ""),
                      vidpid, port.get("serial_number", ""))
            for column, value in enumerate(values):
                item = _item(value)
                item.setTextAlignment(Qt.AlignCenter)
                self.port_candidates.setItem(row, column, item)"""
assert old in t, "candidates anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("T32 applied")