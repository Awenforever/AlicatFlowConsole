
from pathlib import Path
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = ROOT / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")

# import
old = "from ..protocol import (build_register_read, build_register_write,"
new = "from ..dwell import SummaryRecorder\nfrom ..protocol import (build_register_read, build_register_write,"
assert old in t
t = t.replace(old, new, 1)

# auto-step toggle in the action row
old = """        self.shut_btn = QPushButton("全部归零")
        self.shut_btn.setObjectName("danger")
        self.shut_btn.clicked.connect(self.shut_all)
        for b in (self.previous_btn, self.next_btn, self.apply_btn, self.shut_btn):
            b.setMinimumHeight(32)
            bl.addWidget(b, 1)"""
new = """        self.shut_btn = QPushButton("全部归零")
        self.shut_btn.setObjectName("danger")
        self.shut_btn.clicked.connect(self.shut_all)
        self.auto_step_btn = QPushButton("自动步进")
        self.auto_step_btn.setCheckable(True)
        self.auto_step_btn.setToolTip(
            "应用成功后按 Excel 保温列自动进入下一条；随时可取消")
        self.auto_step_btn.toggled.connect(self.set_auto_step)
        for b in (self.previous_btn, self.next_btn, self.apply_btn,
                  self.auto_step_btn, self.shut_btn):
            b.setMinimumHeight(32)
            bl.addWidget(b, 1)"""
assert old in t
t = t.replace(old, new, 1)

# state init: reuse a stable anchor
old = "        self._pending_units: dict[str, str] = {}"
new = """        self._pending_units: dict[str, str] = {}
        self._auto_step = False
        self._dwell_recorder: SummaryRecorder | None = None
        self._dwell_condition = ""
        self._dwell_seconds = 0.0
        self._dwell_deadline = 0.0
        self._dwell_timer = QTimer(self)
        self._dwell_timer.setSingleShot(True)
        self._dwell_timer.timeout.connect(self._finish_dwell)
        self._dwell_ticker = QTimer(self)
        self._dwell_ticker.setInterval(1000)
        self._dwell_ticker.timeout.connect(self._update_dwell_status)"""
assert old in t
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("auto-step toggle and dwell state added")
