
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

pairs = [
    ('''        self.temp_label = QLabel("—")
        self.temp_label.setStyleSheet("font-size:11.8px; color:#667085;")
        self.temp_label.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)''',
     '''        # ElidedLabel, not QLabel: a plain QLabel reports its text width as a
        # minimum, which pushed the panel minimum wider than the window once a
        # third reading joined this row.
        self.temp_label = ElidedLabel("—")
        self.temp_label.setStyleSheet("font-size:11.8px; color:#667085;")'''),
    ('''        self.pressure_label = QLabel("—")
        self.pressure_label.setStyleSheet("font-size:11.8px; color:#667085;")
        self.pressure_label.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Preferred)''',
     '''        self.pressure_label = ElidedLabel("—")
        self.pressure_label.setStyleSheet("font-size:11.8px; color:#667085;")'''),
    ('''        self.velocity_label = QLabel("—")
        self.velocity_label.setStyleSheet("font-size:11.8px; color:#667085;")
        self.velocity_label.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Preferred
        )''',
     '''        self.velocity_label = ElidedLabel("—")
        self.velocity_label.setStyleSheet("font-size:11.8px; color:#667085;")'''),
    ('''        self.temp_label = QLabel("—")
        self.temp_label.setStyleSheet("font-size:9.5px; color:#667085;")''',
     '''        self.temp_label = ElidedLabel("—")
        self.temp_label.setStyleSheet("font-size:9.5px; color:#667085;")'''),
    ('''        self.pressure_label = QLabel("—")
        self.pressure_label.setStyleSheet("font-size:9.5px; color:#667085;")''',
     '''        self.pressure_label = ElidedLabel("—")
        self.pressure_label.setStyleSheet("font-size:9.5px; color:#667085;")'''),
    ('''        self.velocity_label = QLabel("—")
        self.velocity_label.setStyleSheet("font-size:9.5px; color:#667085;")''',
     '''        self.velocity_label = ElidedLabel("—")
        self.velocity_label.setStyleSheet("font-size:9.5px; color:#667085;")'''),
]
for old, new in pairs:
    assert old in text, old.splitlines()[0]
    text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("six meta labels are now elided")
