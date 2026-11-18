from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
t = p.read_text(encoding="utf-8")
old = """        self._dash_hint = QLabel("")
        self._dash_hint.setObjectName("cardHint")
        head.addWidget(self._dash_hint)
        head.addStretch(1)"""
new = """        head.addStretch(1)"""
assert old in t, "hint widget anchor"
t = t.replace(old, new, 1)
old2 = """        total = table.rowCount()
        self._dash_hint.setText(
            "{} 台 · 已绑定来源列 {} · 在线 {}".format(total, bound, online))
        self._dash_remove_btn.setEnabled(total > 1)"""
new2 = """        total = table.rowCount()
        self._dash_remove_btn.setEnabled(total > 1)"""
assert old2 in t, "hint text anchor"
t = t.replace(old2, new2, 1)
p.write_text(t, encoding="utf-8")
print("T27 applied")