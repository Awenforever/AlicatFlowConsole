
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


sub('alicat_console/ui/dialogs.py',
    '''    def _toggle_scan(self) -> None:''',
    '''    def exec(self) -> int:  # noqa: N802 - Qt API
        # Re-apply the size once the native window exists: the constructor's
        # resize runs before it does, and being mapped at the platform default
        # size is what flashed as a tiny titled box on the scan click.
        self.resize(1120, 620)
        return super().exec()

    def _toggle_scan(self) -> None:''')
print('exec override added')
