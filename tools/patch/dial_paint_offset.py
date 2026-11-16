
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# revert the wrapper: manual placement of the mini dial depends on the card
# being the slot's parent
old = """        gauge_row.addWidget(self._right_slot, 0)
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
new = """        gauge_row.addWidget(self._right_slot, 0)
        root.addLayout(gauge_row, 1)"""
assert old in text, "wrapper anchor"
text = text.replace(old, new, 1)

# the dial itself moves up 3 px inside its box; nothing else in the card moves
old2 = """        self.gauge = FlowGauge(self)
        self.gauge.show_setpoint_text = False"""
new2 = """        self.gauge = FlowGauge(self)
        self.gauge.show_setpoint_text = False
        # The tile reserves a strip above the arc for its alert; 3 px of it
        # are given back by drawing the dial a little higher in its own box.
        self.gauge.dial_offset = -3"""
assert old2 in text, "gauge anchor"
text = text.replace(old2, new2, 1)

# FlowGauge: honour that offset when it computes the arc centre
old3 = """        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)"""
new3 = """        cy += getattr(self, "dial_offset", 0)
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)"""
assert old3 in text, "paint anchor"
text = text.replace(old3, new3, 1)

old4 = """        self.setMinimumHeight(72)"""
new4 = """        self.setMinimumHeight(72)
        self.dial_offset = 0"""
assert old4 in text
text = text.replace(old4, new4, 1)
p.write_text(text, encoding="utf-8")
print("dial drawn 3px higher")
