
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# placeholders lose the Chinese words too
text = text.replace('self.temp_label = QLabel("温度 —")', 'self.temp_label = QLabel("—")')
text = text.replace('self.pressure_label = QLabel("绝压 —")', 'self.pressure_label = QLabel("—")')
text = text.replace('self.velocity_label = QLabel("流速 —")', 'self.velocity_label = QLabel("—")')
text = text.replace('self.velocity_label = QLabel("流速 —", self)',
                    'self.velocity_label = QLabel("—", self)')

old = """            f"温度 {_fmt(state.temperature, 1)} °C"
            if state.temperature is not None else "温度 —"
        )
        self.pressure_label.setText(
            "绝压 " + format_pressure(state.pressure, self.pressure_unit))
        self.velocity_label.setText(
            f"流速 {state.velocity:.2f} m/s"
            if state.velocity is not None else "流速 —"
        )"""
new = """            f"{_fmt(state.temperature, 1)} °C"
            if state.temperature is not None else "—"
        )
        self.pressure_label.setText(
            format_pressure(state.pressure, self.pressure_unit))
        self.velocity_label.setText(
            f"{state.velocity:.2f} m/s"
            if state.velocity is not None else "—"
        )"""
count = text.count(old)
assert count == 2, f"blocks found {count}"
text = text.replace(old, new)

# list row: tight inside an item, clear between items
old2 = """        top_meta = QHBoxLayout()
        top_meta.setContentsMargins(0, 0, 0, 0)
        top_meta.setSpacing(4)"""
new2 = """        top_meta = QHBoxLayout()
        top_meta.setContentsMargins(0, 0, 0, 0)
        # Icon hugs its value (one item); items are separated by 10 px so the
        # three readings stay visually distinct without any words.
        top_meta.setSpacing(3)"""
assert old2 in text, "list spacing anchor"
text = text.replace(old2, new2, 1)

old3 = """        top_meta.addWidget(temp_icon)
        top_meta.addWidget(self.temp_label)
        top_meta.addSpacing(5)
        top_meta.addWidget(press_icon)
        top_meta.addWidget(self.pressure_label)
        top_meta.addSpacing(5)
        top_meta.addWidget(wind_icon)
        top_meta.addWidget(self.velocity_label)"""
new3 = """        top_meta.addWidget(temp_icon)
        top_meta.addWidget(self.temp_label)
        top_meta.addSpacing(10)
        top_meta.addWidget(press_icon)
        top_meta.addWidget(self.pressure_label)
        top_meta.addSpacing(10)
        top_meta.addWidget(wind_icon)
        top_meta.addWidget(self.velocity_label)"""
assert old3 in text, "list items anchor"
text = text.replace(old3, new3, 1)

# grid row: same rule
old4 = """        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(4)"""
new4 = """        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        # Same rule as the list row: tight inside an item, 6 px between items.
        meta_row.setSpacing(3)"""
assert old4 in text, "grid spacing anchor"
text = text.replace(old4, new4, 1)

old5 = """        meta_row.addWidget(temp_icon)
        meta_row.addWidget(self.temp_label)
        meta_row.addSpacing(5)
        meta_row.addWidget(press_icon)
        meta_row.addWidget(self.pressure_label)
        meta_row.addSpacing(5)
        meta_row.addWidget(wind_icon)
        meta_row.addWidget(self.velocity_label)"""
new5 = """        meta_row.addWidget(temp_icon)
        meta_row.addWidget(self.temp_label)
        meta_row.addSpacing(6)
        meta_row.addWidget(press_icon)
        meta_row.addWidget(self.pressure_label)
        meta_row.addSpacing(6)
        meta_row.addWidget(wind_icon)
        meta_row.addWidget(self.velocity_label)"""
assert old5 in text, "grid items anchor"
text = text.replace(old5, new5, 1)
p.write_text(text, encoding="utf-8")
print("meta rows are symbol+value+unit only")
