from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
t = t.replace('        self.pressure_sign.setFixedWidth(6)',
              '        self.pressure_sign.setFixedWidth(8)', 1)
t = t.replace('        self.pressure_sign.setFixedWidth(5)',
              '        self.pressure_sign.setFixedWidth(7)', 1)
p.write_text(t, encoding="utf-8")
print("sign slot widened")