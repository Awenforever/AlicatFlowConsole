
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """        gauge_row.addWidget(self._right_slot, 0)
        root.addLayout(gauge_row, 1)"""
new = """        gauge_row.addWidget(self._right_slot, 0)
        # A 6 px strip under the dial lifts the whole dial block by 3 px
        # (its centre moves up by half of it): the reserved blank above the
        # arc shrinks by 3 px without moving the header, the setpoint row or
        # the meta line.
        gauge_holder = QWidget(self)
        gauge_holder.setObjectName("gaugeHolder")
        gauge_holder.setAttribute(Qt.WA_NoSystemBackground, True)
        gauge_holder.setStyleSheet("background: transparent;")
        holder_box = QVBoxLayout(gauge_holder)
        holder_box.setContentsMargins(0, 0, 0, 6)
        holder_box.setSpacing(0)
        holder_box.addLayout(gauge_row, 1)
        root.addWidget(gauge_holder, 1)"""
assert old in text, "gauge row anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("dial block lifted")
