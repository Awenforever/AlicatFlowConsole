
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:60])
    write(path, t.replace(old, new, 1))


# the safety page already owns the failure policy; the crash policy belongs beside it
sub('alicat_console/ui/dialogs.py',
    '''        self.poll_ms = QSpinBox()''',
    '''        self.crash_combo = FlatCombo()
        self.crash_combo.addItem("归零并关阀（安全）", "zero")
        self.crash_combo.addItem("只关阀，保持设定", "hold")
        idx_crash = self.crash_combo.findData(getattr(self.cfg, "crash_policy", "zero"))
        self.crash_combo.setCurrentIndex(max(0, idx_crash))

        self.poll_ms = QSpinBox()''')

sub('alicat_console/ui/dialogs.py',
    '        field(0, 0, "失败策略", self.failure_combo)',
    '        field(0, 0, "失败策略", self.failure_combo)\n        field(1, 0, "界面崩溃时", self.crash_combo)')

sub('alicat_console/ui/dialogs.py',
    '''        new.safety.on_failure = str(self.failure_combo.currentData() or "shut_all")''',
    '''        new.safety.on_failure = str(self.failure_combo.currentData() or "shut_all")
        new.crash_policy = str(self.crash_combo.currentData() or "zero")''')
print('crash policy sits next to the failure policy')
