
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """        left_split = QSplitter(Qt.Vertical)
        left_split.setChildrenCollapsible(False)
        left_split.addWidget(self.table_body)
        left_split.addWidget(self.log_panel)
        left_split.setStretchFactor(0, 4)
        left_split.setStretchFactor(1, 1)
        left_split.setSizes([440, 180])
        self.left_split = left_split
        ll.addWidget(left_split, 1)
        split.addWidget(left_panel)"""
new = """        # The table owns this card now; the log is its own card below it.
        ll.addWidget(self.table_body, 1)

        # Three sibling panels: 实验工况表 / 运行日志 / MFC 设备控制.  The log
        # used to sit inside the table card, which read as a sub-section.
        left_split = QSplitter(Qt.Vertical)
        left_split.setChildrenCollapsible(False)
        left_split.setHandleWidth(6)
        left_split.setOpaqueResize(True)
        left_split.setStyleSheet(
            "QSplitter::handle { background: transparent; }"
            "QSplitter::handle:hover { background: #DBEAFE; }"
        )
        left_split.addWidget(left_panel)
        left_split.addWidget(self.log_panel)
        left_split.setStretchFactor(0, 4)
        left_split.setStretchFactor(1, 1)
        left_split.setSizes([560, 220])
        self.left_split = left_split
        split.addWidget(left_split)"""
assert old in text, "left split anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("log panel promoted to a sibling card")
