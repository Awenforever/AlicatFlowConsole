
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# list view
old_list = '''        self.temp_label = QLabel("—")
        self.temp_label.setStyleSheet("font-size:11.8px; color:#667085;")
        self.temp_label.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)'''
new_list = '''        # ElidedLabel, not QLabel: a plain QLabel reports its text width as a
        # minimum, which pushed the whole panel minimum wider than the window
        # once a third reading joined this row.
        self.temp_label = ElidedLabel("—")
        self.temp_label.setStyleSheet("font-size:11.8px; color:#667085;")'''
assert old_list in text, "list temp anchor"
text = text.replace(old_list, new_list, 1)

old_p = '''        self.pressure_label = QLabel("—")
        self.pressure_label.setStyleSheet("font-size:11.8px; color:#667085;")
        self.pressure_label.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Preferred)'''
new_p = '''        self.pressure_label = ElidedLabel("—")
        self.pressure_label.setStyleSheet("font-size:11.8px; color:#667085;")'''
assert old_p in text, "list press anchor"
text = text.replace(old_p, new_p, 1)

old_v = '''        self.velocity_label = QLabel("—", self)
        self.velocity_label.setStyleSheet("font-size:11.8px; color:#667085;")
        self.velocity_label.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Preferred
        )'''
new_v = '''        self.velocity_label = ElidedLabel("—", self)
        self.velocity_label.setStyleSheet("font-size:11.8px; color:#667085;")'''
assert old_v in text, "list vel anchor"
text = text.replace(old_v, new_v, 1)

# grid view
old_g = '''        self.temp_label = QLabel("—")
        self.temp_label.setStyleSheet("font-size:9.5px; color:#667085;")'''
new_g = '''        self.temp_label = ElidedLabel("—")
        self.temp_label.setStyleSheet("font-size:9.5px; color:#667085;")'''
assert old_g in text, "grid temp anchor"
text = text.replace(old_g, new_g, 1)

old_gp = '''        self.pressure_label = QLabel("—")
        self.pressure_label.setStyleSheet("font-size:9.5px; color:#667085;")'''
new_gp = '''        self.pressure_label = ElidedLabel("—")
        self.pressure_label.setStyleSheet("font-size:9.5px; color:#667085;")'''
assert old_gp in text, "grid press anchor"
text = text.replace(old_gp, new_gp, 1)

old_gv = '''        self.velocity_label = QLabel("—", self)
        self.velocity_label.setStyleSheet("font-size:9.5px; color:#667085;")'''
new_gv = '''        self.velocity_label = ElidedLabel("—", self)
        self.velocity_label.setStyleSheet("font-size:9.5px; color:#667085;")'''
assert old_gv in text, "grid vel anchor"
text = text.replace(old_gv, new_gv, 1)
p.write_text(text, encoding="utf-8")
print("meta labels can now shrink")
