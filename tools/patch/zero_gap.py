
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


sub('alicat_console/engine.py',
    '''        self._zero_started: dict[str, float] = {}''',
    '''        self._zero_started: dict[str, float] = {}
        self._zero_last: dict[str, float] = {}''')

sub('alicat_console/engine.py',
    '''    ZERO_WINDOW_S = 8.0''',
    '''    ZERO_WINDOW_S = 8.0
    # A gap longer than this breaks "continuous": the window restarts instead
    # of freezing on the first sample after a reconnect.
    ZERO_GAP_S = 2.0''')

sub('alicat_console/engine.py',
    '''        now = time.monotonic()
        window = self._zero_window.setdefault(device_id, [])
        if not window:
            self._zero_started[device_id] = now
        window.append(float(pressure))''',
    '''        now = time.monotonic()
        window = self._zero_window.setdefault(device_id, [])
        last = self._zero_last.get(device_id)
        if last is not None and now - last > self.ZERO_GAP_S:
            window.clear()
        if not window:
            self._zero_started[device_id] = now
        window.append(float(pressure))
        self._zero_last[device_id] = now''')

sub('tests/test_gauge_pressure.py',
    '''    def test_no_pressure_means_no_zero_yet(self):''',
    '''    def test_a_gap_restarts_the_continuous_window(self):
        import time

        engine = self._engine()
        engine.ZERO_WINDOW_S = 999.0
        engine.ZERO_GAP_S = 0.05
        engine._capture_zero("d1", 14.0)
        time.sleep(0.08)
        # After a gap the old sample must not count: the window starts again.
        zero = engine._capture_zero("d1", 15.0)
        self.assertAlmostEqual(zero, 15.0, places=4)

    def test_no_pressure_means_no_zero_yet(self):''')
print('zero window restarts after a gap')
