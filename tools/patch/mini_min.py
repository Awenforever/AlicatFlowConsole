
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


# remember the scale: _place_grid_right and several painters read it
sub('alicat_console/ui/main_window.py',
    '''        m = CardMetrics.base().scaled(s)
        self._metrics = m''',
    '''        m = CardMetrics.base().scaled(s)
        self._metrics = m
        self._ui_scale = float(s)''')

# the mini dial is positioned by the slot, so its minimum must not clamp it
sub('alicat_console/ui/main_window.py',
    '''            mini = get("mini")
            if mini is not None:
                mini.setMinimumSize(m.mini_w, m.mini_h)''',
    '''            mini = get("mini")
            if mini is not None:
                # Placement owns the size; a minimum here silently clamped the
                # dial and pushed it over the full-scale label.
                mini.setMinimumSize(max(16, int(round(16 * s))),
                                    max(16, int(round(16 * s))))''')
print('scale stored and mini minimum relaxed')
