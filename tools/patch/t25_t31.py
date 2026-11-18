from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")

# T25: the diagnostics window already refreshes itself every second
p = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
t = p.read_text(encoding="utf-8")
old = """        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.refresh)
        row.addWidget(refresh)
        return row"""
new = """        # No refresh button: the window refreshes itself every second.
        return row"""
assert old in t, "refresh anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")

# T26 / T30 / T31 in the settings dialog
p2 = root / "alicat_console" / "ui" / "dialogs.py"
t2 = p2.read_text(encoding="utf-8")
t2 = t2.replace('"ID", "COM 口（留空=自动匹配）", "波特率", "VID", "PID", "USB 序列号",',
                '"ID", "COM 口", "波特率", "VID", "PID", "USB 序列号",', 1)
old30 = """        configured_box.addWidget(QLabel(
            "COM 留空 = 按 VID/PID/序列号自动匹配；波特率默认 19200。"))"""
assert old30 in t2, "t30 anchor"
t2 = t2.replace(old30, "", 1)
old31 = """        detected_card, detected_box = self._card(
            "系统检测到的串口", "选中一行，再点右侧按钮填进已配置串口")"""
new31 = """        detected_card, detected_box = self._card("系统检测到的串口")"""
assert old31 in t2, "t31 anchor"
t2 = t2.replace(old31, new31, 1)
p2.write_text(t2, encoding="utf-8")
print("T25 T26 T30 T31 applied")