
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:70])
    write(path, t.replace(old, new, 1))


# --- dialogs get a single close light, like macOS auxiliary windows ------
sub('alicat_console/ui/mac_chrome.py',
    '''LIGHTS = (("#FF5F57", "close"), ("#FEBC2E", "min"), ("#28C840", "zoom"))''',
    '''# Auxiliary windows on macOS carry a single close light; minimise and zoom
# belong to the main window and here they operated on the parent instead.
LIGHTS = (("#FF5F57", "close"),)''')

sub('alicat_console/ui/mac_chrome.py',
    '''        self.setFixedSize(58, 16)''',
    '''        self.setFixedSize(18, 16)''')

sub('alicat_console/ui/mac_chrome.py',
    '''        index = event.position().x() // 20
        if index == 0:
            self._dialog.reject()
        elif index == 1:
            self._dialog.showMinimized()''',
    '''        self._dialog.reject()''')

# --- settings: an Apply button that saves without closing ----------------
sub('alicat_console/ui/dialogs.py',
    '''    def accept(self) -> None:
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
        super().accept()''',
    '''    def _save(self) -> bool:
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
            super().accept()''')

sub('alicat_console/ui/dialogs.py',
    '''        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("保存")''',
    '''        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.apply_btn = buttons.addButton("应用", QDialogButtonBox.ApplyRole)
        self.apply_btn.clicked.connect(self.apply_changes)
        buttons.button(QDialogButtonBox.Ok).setText("保存")''')
print('single close light and settings apply')
