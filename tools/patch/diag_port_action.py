
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# --- logic: give the multi-candidate case a real action ----------------
p = root / "alicat_console" / "diagnostics.py"
text = p.read_text(encoding="utf-8")
old = '''                findings.append(Finding(
                    SEVERITY_ERROR,
                    f"串口组 {port_id} 的端口不存在",
                    detail,
                    fix="port" if fix.actionable else None,
                    fix_hint=(f"改用 {fix.new_port}" if fix.new_port
                              else "打开全局设置"),
                    data={"port_fix": fix},
                ))'''
new = '''                if fix.actionable:
                    fix_id, hint = "port", f"改用 {fix.new_port}"
                elif fix.candidates:
                    fix_id, hint = "port_options", "选择端口"
                else:
                    fix_id, hint = "open_settings", "打开全局设置"
                findings.append(Finding(
                    SEVERITY_ERROR,
                    f"串口组 {port_id} 的端口不存在",
                    detail,
                    fix=fix_id,
                    fix_hint=hint,
                    data={"port_fix": fix},
                ))'''
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("logic updated")

# --- dialog: render the combo, never an inert button -------------------
d = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
t = d.read_text(encoding="utf-8")
old_btn = '''        if finding.fix_hint:
            action = QPushButton(finding.fix_hint)
            action.setObjectName("issueAction")
            action.clicked.connect(
                lambda _checked=False, target=finding: self._apply_fix(target))
            row.addWidget(action, 0, Qt.AlignVCenter)'''
new_btn = '''        if finding.fix == "port_options":
            port_fix = finding.data.get("port_fix")
            picker = QComboBox()
            picker.addItems(list(getattr(port_fix, "candidates", [])))
            picker.setFixedWidth(120)
            row.addWidget(picker, 0, Qt.AlignVCenter)
            apply_btn = QPushButton("改用")
            apply_btn.setObjectName("issueAction")
            apply_btn.clicked.connect(
                lambda _checked=False, target=finding, box=picker:
                self._apply_picked_port(target, box.currentText()))
            row.addWidget(apply_btn, 0, Qt.AlignVCenter)
        elif finding.fix_hint and finding.fix:
            action = QPushButton(finding.fix_hint)
            action.setObjectName("issueAction")
            action.clicked.connect(
                lambda _checked=False, target=finding: self._apply_fix(target))
            row.addWidget(action, 0, Qt.AlignVCenter)'''
assert old_btn in t
t = t.replace(old_btn, new_btn, 1)

old_apply = '''    def _apply_port_fix(self, port_fix) -> bool:'''
new_apply = '''    def _apply_picked_port(self, finding: Finding, chosen: str) -> None:
        port_fix = finding.data.get("port_fix")
        if port_fix is None or not chosen:
            return
        port_fix.new_port = chosen
        self._apply_fix(finding)

    def _apply_port_fix(self, port_fix) -> bool:'''
assert old_apply in t
t = t.replace(old_apply, new_apply, 1)

# pane styling + combo import
t = t.replace(
    "QTabBar { background: transparent; }",
    "QTabWidget::pane { border: none; background: transparent; }\n"
    "QTabWidget::tab-bar { alignment: left; }\n"
    "QTabBar { background: transparent; }", 1)
t = t.replace(
    "    QAbstractItemView, QDialog, QDialogButtonBox, QFileDialog, QFrame,",
    "    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFrame,", 1)
d.write_text(t, encoding="utf-8")
print("dialog updated")
