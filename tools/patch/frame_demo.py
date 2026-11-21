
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


# The scan dialog must never be mapped at the platform default size: Windows
# creates the native window and paints its frame before Qt's resize lands,
# which is the tiny titled box the operator caught for one frame.
sub('alicat_console/ui/dialogs.py',
    '''        self.resize(1120, 620)
        self.setModal(True)''',
    '''        self.resize(1120, 620)
        self.setMinimumSize(1120, 620)
        self.setModal(True)''')

sub('alicat_console/ui/dialogs.py',
    '''    def _start_scan(self) -> None:''',
    '''    def exec(self) -> int:  # noqa: N802 - Qt API
        # Re-apply the size once the native window exists: the constructor's
        # resize runs before it does, and a mapped-at-default frame is what
        # flashed for one frame when the scan button was clicked.
        self.resize(1120, 620)
        return super().exec()

    def _start_scan(self) -> None:''')

# A demo toggle that arrives mid-switch used to be dropped while the toolbar
# already showed it as checked, so the next scan probed real ports.
sub('alicat_console/ui/main_window.py',
    '''    def set_demo_mode(self, checked: bool) -> None:
        if self._switching_mode:
            return''',
    '''    def set_demo_mode(self, checked: bool) -> None:
        if self._switching_mode:
            # Dropping the request is fine, but the button must go back to the
            # real state: a checked box that was never applied made 扫描设备
            # probe real COM ports while the window claimed to be in demo.
            self.action_demo.blockSignals(True)
            self.action_demo.setChecked(self.demo)
            self.action_demo.blockSignals(False)
            self._append_log("INFO", "模式正在切换，演示开关已复位，请稍后再试。")
            return''')
print('scan frame and demo toggle fixed')
