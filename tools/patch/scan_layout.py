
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


# --- scan dialog: progress + buttons on one row ---------------------------
sub('alicat_console/ui/dialogs.py',
    '''        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        self.title = QLabel("可直接扫描，不需要先连接设备")''',
    '''        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.setSpacing(10)
        self.progress = QLabel("准备扫描…")
        self.progress.setStyleSheet(
            "font-size:13px; font-weight:600; color:#175CD3;")
        top.addWidget(self.progress, 1)
        self.title = QLabel("可直接扫描，不需要先连接设备")''')

sub('alicat_console/ui/dialogs.py',
    '''        self.progress = QLabel("准备扫描…")
        self.progress.setStyleSheet("font-size:13px; font-weight:600; color:#175CD3;")
        layout.addWidget(self.progress)
        self.scan_bar = QProgressBar()''',
    '''        self.scan_bar = QProgressBar()''')

sub('alicat_console/ui/dialogs.py',
    '''        self.table = QTableWidget(0, len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)''',
    '''        self.table = QTableWidget(0, len(self.HEADERS))
        # The operator's rule for this table: rows only, no vertical rules.
        self.table.setShowGrid(False)
        self.table.setHorizontalHeaderLabels(self.HEADERS)''')

# --- one showEvent (there were two, the second shadowed the first) --------
sub('alicat_console/ui/dialogs.py',
    '''    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(0, self._position_header_check)

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        from PySide6.QtCore import QTimer

        QTimer.singleShot(0, lambda: self.setWindowOpacity(1.0))''',
    '''    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        QTimer.singleShot(0, self._position_header_check)
        QTimer.singleShot(0, lambda: self.setWindowOpacity(1.0))''')
print('scan dialog layout, grid and showEvent fixed')
