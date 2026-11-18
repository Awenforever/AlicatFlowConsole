
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """        self.temp_label = QLabel("气体温度 —")
        self.temp_label.setStyleSheet("font-size:11.8px; color:#667085;")
        self.temp_label.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        wind_icon = QLabel()"""
new = """        self.temp_label = QLabel("温度 —")
        self.temp_label.setStyleSheet("font-size:11.8px; color:#667085;")
        self.temp_label.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        press_icon = QLabel()
        press_icon.setPixmap(icon("pressure", "#7C3AED", 12).pixmap(12, 12))
        press_icon.setFixedSize(13, 13)
        self.pressure_label = QLabel("绝压 —")
        self.pressure_label.setStyleSheet("font-size:11.8px; color:#667085;")
        self.pressure_label.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Preferred)
        wind_icon = QLabel()"""
assert old in text, "list label anchor"
text = text.replace(old, new, 1)

old2 = """        top_meta.addWidget(temp_icon)
        top_meta.addWidget(self.temp_label)
        top_meta.addSpacing(5)
        top_meta.addWidget(wind_icon)"""
new2 = """        top_meta.addWidget(temp_icon)
        top_meta.addWidget(self.temp_label)
        top_meta.addSpacing(5)
        top_meta.addWidget(press_icon)
        top_meta.addWidget(self.pressure_label)
        top_meta.addSpacing(5)
        top_meta.addWidget(wind_icon)"""
assert old2 in text, "list add anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("list meta row now has pressure")
