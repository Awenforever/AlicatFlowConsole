from pathlib import Path
ROOT = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'dialogs.py'
t = p.read_text(encoding='utf-8')
old = r'''    def accept(self) -> None:
        try:
            new = self._collect()
        except Exception as exc:
            QMessageBox.critical(self, "设置错误", f"无法读取输入：{exc}")
            return
        errors, _ = validate_config(new)
        if errors:
            QMessageBox.critical(self, "设置校验失败", "\n".join(errors[:10]))
            return
        self.cfg = new
        save_config(self.cfg)
        self.updated = True
        super().accept()'''
assert old in t, 'accept block'
new = r'''    def _save(self) -> bool:
        try:
            new = self._collect()
        except Exception as exc:
            QMessageBox.critical(self, "设置错误", f"无法读取输入：{exc}")
            return False
        errors, _ = validate_config(new)
        if errors:
            QMessageBox.critical(self, "设置校验失败", "\n".join(errors[:10]))
            return False
        self.cfg = new
        save_config(self.cfg)
        self.updated = True
        return True

    def apply_changes(self) -> None:
        """Save and stay open, so switching tabs no longer loses edits."""
        if not self._save():
            return
        button = getattr(self, "apply_btn", None)
        if button is None:
            return
        button.setText("已应用")
        QTimer.singleShot(1200, lambda: button.setText("应用"))

    def accept(self) -> None:
        if self._save():
            super().accept()'''
t = t.replace(old, new, 1)
old2 = r'''        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("保存")'''
assert old2 in t, 'button box'
new2 = r'''        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.apply_btn = buttons.addButton("应用", QDialogButtonBox.ApplyRole)
        self.apply_btn.clicked.connect(self.apply_changes)
        buttons.button(QDialogButtonBox.Ok).setText("保存")'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('settings apply wired')