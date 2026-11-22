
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


# height is a hard limit: manual grid still cannot show two rows that do not fit
sub('alicat_console/ui/main_window.py',
    '''        if (self.cfg.ui_view_mode == "grid"
                and not getattr(self.cfg, "ui_view_mode_manual", False)
                and self._grid_cannot_fit_two_rows()):''',
    '''        if (self.cfg.ui_view_mode == "grid"
                and self._grid_cannot_fit_two_rows()):''')
print('height rule no longer gated on manual')
