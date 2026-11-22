
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


# add MacDialog to the chrome module
p = ROOT / 'alicat_console' / 'ui' / 'mac_chrome.py'
t = p.read_text(encoding='utf-8')
t = t.replace('''def attach_mac_chrome(dialog: QDialog, title: str) -> None:''',
'''class MacDialog(QDialog):
    """Dialog whose native frame never exists: created frameless up front."""

    MAC_TITLE = ""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._mac_ready = False

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        if not getattr(self, "_mac_ready", False):
            self._mac_ready = True
            attach_mac_chrome(self, self.windowTitle() or self.MAC_TITLE)
        super().showEvent(event)


def attach_mac_chrome(dialog: QDialog, title: str) -> None:''', 1)
p.write_text(t, encoding='utf-8')

# swap the base class in every dialog module
imports = {
    'alicat_console/ui/dialogs.py': 'from .mac_chrome import MacDialog',
    'alicat_console/ui/device_dialog.py': 'from .mac_chrome import MacDialog',
    'alicat_console/ui/diagnostics_dialog.py': 'from .mac_chrome import MacDialog',
    'alicat_console/ui/help_dialog.py': 'from .mac_chrome import MacDialog',
}
for rel, imp in imports.items():
    path = ROOT / rel
    body = path.read_text(encoding='utf-8')
    if imp not in body:
        lines = body.split(chr(10))
        insert_at = 0
        for index, line in enumerate(lines):
            if line.startswith('from PySide6') or line.startswith('import '):
                insert_at = index + 1
        lines.insert(insert_at, imp)
        body = chr(10).join(lines)
    body = body.replace('(QDialog):', '(MacDialog):')
    path.write_text(body, encoding='utf-8')

# the settings dialog already attaches by hand; the base class does it now
p = ROOT / 'alicat_console' / 'ui' / 'dialogs.py'
t = p.read_text(encoding='utf-8')
t = t.replace('''
        from .mac_chrome import attach_mac_chrome

        attach_mac_chrome(self, "全局设置")''', '', 1)
p.write_text(t, encoding='utf-8')
print('all dialogs now use MacDialog')
