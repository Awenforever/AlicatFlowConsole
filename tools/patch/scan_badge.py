
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

old = """        self.demo_label = QLabel("演示模式" if demo else "只读扫描")
        self.demo_label.setStyleSheet(
            "font-size:10.5px; color:#175CD3; background:#EFF8FF;"
            "border-radius:7px; padding:3px 8px;"
        )
        top.addWidget(self.demo_label)"""
new = """        # Only demo needs a badge here; "只读扫描" described the protocol, not a
        # mode the operator can act on, and it read like a second button.
        self.demo_label = QLabel("演示模式")
        self.demo_label.setStyleSheet(
            "font-size:10.5px; color:#175CD3; background:#EFF8FF;"
            "border-radius:7px; padding:3px 8px;"
        )
        self.demo_label.setVisible(bool(demo))
        top.addWidget(self.demo_label)"""
assert old in text, "demo label anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("read-only scan badge removed")
