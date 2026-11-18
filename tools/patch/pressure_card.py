
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# --- list card: insert a pressure label between temperature and velocity ---
old_list = """        self.velocity_label = QLabel("估算流速 —", self)
        self.velocity_label.setStyleSheet("font-size:11.8px; color:#667085;")
        self.velocity_label.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Preferred
        )
        top_meta.addWidget(temp_icon)
        top_meta.addWidget(self.temp_label)
        top_meta.addSpacing(5)
        top_meta.addWidget(wind_icon)
        top_meta.addWidget(self.velocity_label)"""
new_list = """        self.velocity_label = QLabel("流速 —", self)
        self.velocity_label.setStyleSheet("font-size:11.8px; color:#667085;")
        self.velocity_label.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Preferred
        )
        press_icon = QLabel()
        press_icon.setPixmap(icon("pressure", "#7C3AED", 12).pixmap(12, 12))
        press_icon.setFixedSize(13, 13)
        self.pressure_label = QLabel("绝压 —", self)
        self.pressure_label.setStyleSheet("font-size:11.8px; color:#667085;")
        self.pressure_label.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Preferred
        )
        top_meta.addWidget(temp_icon)
        top_meta.addWidget(self.temp_label)
        top_meta.addSpacing(5)
        top_meta.addWidget(press_icon)
        top_meta.addWidget(self.pressure_label)
        top_meta.addSpacing(5)
        top_meta.addWidget(wind_icon)
        top_meta.addWidget(self.velocity_label)"""
assert old_list in text, "list meta anchor"
text = text.replace(old_list, new_list, 1)
text = text.replace('self.temp_label = QLabel("气体温度 —")',
                    'self.temp_label = QLabel("温度 —")', 1)

# --- list card text updates ---
old_l2 = """        self.temp_label.setText(
            f"气体温度  {_fmt(state.temperature, 1)} °C"
            if state.temperature is not None else "气体温度  —"
        )
        self.velocity_label.setText(
            f"估算流速  {state.velocity:.2f} m/s"
            if state.velocity is not None else "估算流速  —"
        )"""
new_l2 = """        self.temp_label.setText(
            f"温度 {_fmt(state.temperature, 1)} °C"
            if state.temperature is not None else "温度 —"
        )
        self.pressure_label.setText(
            "绝压 " + format_pressure(state.pressure, self.pressure_unit))
        self.velocity_label.setText(
            f"流速 {state.velocity:.2f} m/s"
            if state.velocity is not None else "流速 —"
        )"""
count = text.count(old_l2)
assert count == 2, f"expected 2 text blocks, found {count}"
text = text.replace(old_l2, new_l2)
p.write_text(text, encoding="utf-8")
print("list + grid text updated")
