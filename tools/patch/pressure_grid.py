
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# grid card: add the pressure label next to temperature
old = """        self.temp_label = QLabel("气体温度 —")
        self.temp_label.setStyleSheet("font-size:9.5px; color:#667085;")
        wind_icon = QLabel()"""
new = """        self.temp_label = QLabel("温度 —")
        self.temp_label.setStyleSheet("font-size:9.5px; color:#667085;")
        press_icon = QLabel()
        press_icon.setPixmap(icon("pressure", "#7C3AED", 10).pixmap(10, 10))
        press_icon.setFixedSize(11, 11)
        self.pressure_label = QLabel("绝压 —")
        self.pressure_label.setStyleSheet("font-size:9.5px; color:#667085;")
        wind_icon = QLabel()"""
assert old in text, "grid label anchor"
text = text.replace(old, new, 1)

old2 = """        meta_row.addWidget(temp_icon)
        meta_row.addWidget(self.temp_label)
        meta_row.addSpacing(3)
        meta_row.addWidget(wind_icon)"""
new2 = """        meta_row.addWidget(temp_icon)
        meta_row.addWidget(self.temp_label)
        meta_row.addSpacing(5)
        meta_row.addWidget(press_icon)
        meta_row.addWidget(self.pressure_label)
        meta_row.addSpacing(5)
        meta_row.addWidget(wind_icon)"""
assert old2 in text, "grid add anchor"
text = text.replace(old2, new2, 1)

text = text.replace('self.velocity_label = QLabel("估算流速 —", self)',
                    'self.velocity_label = QLabel("流速 —", self)', 1)
p.write_text(text, encoding="utf-8")
print("grid meta row now has pressure")
