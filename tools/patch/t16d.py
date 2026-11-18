from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
old = """        self.actual_sign = QLabel("")
        self.actual_sign.setStyleSheet(
            "font-size:12px; font-weight:700; color:#C0322F;")"""
new = """        self.actual_sign = QLabel("")
        self.actual_sign.setFixedHeight(10)
        self.actual_sign.setAlignment(Qt.AlignLeft | Qt.AlignBottom)
        self.actual_sign.setStyleSheet(
            "font-size:12px; font-weight:700; color:#C0322F; padding:0;")"""
assert old in t, "sign anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("sign label tightened")