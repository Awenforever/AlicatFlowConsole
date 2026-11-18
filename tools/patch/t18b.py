from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")

# list view: sign label before the pressure value
old = """        self.pressure_label = AdaptiveLabel("—")
        self.pressure_label.setStyleSheet("font-size:11.8px; color:#667085;")"""
new = """        # The sign owns a fixed slot: a gauge reading crosses zero often, and
        # letting the sign come and go would shift every digit behind it.
        self.pressure_sign = QLabel("")
        self.pressure_sign.setFixedWidth(6)
        self.pressure_sign.setStyleSheet(
            "font-size:11.8px; color:#B54708; font-weight:600;")
        self.pressure_label = AdaptiveLabel("—")
        self.pressure_label.setStyleSheet("font-size:11.8px; color:#667085;")"""
assert old in t, "list press anchor"
t = t.replace(old, new, 1)
old2 = """        top_meta.addWidget(press_icon)
        top_meta.addWidget(self.pressure_label)"""
new2 = """        top_meta.addWidget(press_icon)
        top_meta.addWidget(self.pressure_sign)
        top_meta.addWidget(self.pressure_label)"""
assert old2 in t, "list add anchor"
t = t.replace(old2, new2, 1)

# grid view
old3 = """        self.pressure_label = AdaptiveLabel("—")
        self.pressure_label.setStyleSheet("font-size:9.5px; color:#667085;")"""
new3 = """        self.pressure_sign = QLabel("")
        self.pressure_sign.setFixedWidth(5)
        self.pressure_sign.setStyleSheet(
            "font-size:9.5px; color:#B54708; font-weight:600;")
        self.pressure_label = AdaptiveLabel("—")
        self.pressure_label.setStyleSheet("font-size:9.5px; color:#667085;")"""
assert old3 in t, "grid press anchor"
t = t.replace(old3, new3, 1)
old4 = """        meta_row.addWidget(press_icon)
        meta_row.addWidget(self.pressure_label)"""
new4 = """        meta_row.addWidget(press_icon)
        meta_row.addWidget(self.pressure_sign)
        meta_row.addWidget(self.pressure_label)"""
assert old4 in t, "grid add anchor"
t = t.replace(old4, new4, 1)

# both update blocks
old5 = """        self.pressure_label.setText(state.gauge_text or "—")"""
new5 = """        self.pressure_sign.setText(getattr(state, "gauge_sign", ""))
        self.pressure_label.setText(state.gauge_text or "—")"""
assert t.count(old5) == 2, t.count(old5)
t = t.replace(old5, new5)
p.write_text(t, encoding="utf-8")
print("T18 applied")