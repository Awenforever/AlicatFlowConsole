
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
    '''            frame = self.bus.poll_device(device)
            latency = (time.monotonic() - t0) * 1000.0
            snap = self._snap_from_frame(device, frame, latency)
            was_offline = not old.online
            recovering = was_offline and (old.error or old.retry_count)
            self.snapshots[device.id] = snap''',
    '''            frame = self.bus.poll_device(device)
            latency = (time.monotonic() - t0) * 1000.0
            was_offline = not old.online
            recovering = was_offline and (old.error or old.retry_count)
            if recovering:
                # Reconnecting IS connecting: the operator's rule is a fresh
                # continuous average every time the link is established, and
                # this happens before the frame is turned into a snapshot so
                # the very first sample already belongs to the new window.
                self._reset_zero(device.id)
            snap = self._snap_from_frame(device, frame, latency)
            self.snapshots[device.id] = snap''')

sub('alicat_console/engine.py',
    '''    ZERO_WINDOW_S = 8.0''',
    '''    def _reset_zero(self, device_id: str) -> None:
        self._zero_pressure.pop(device_id, None)
        self._zero_window.pop(device_id, None)
        self._zero_started.pop(device_id, None)
        self._zero_last.pop(device_id, None)

    ZERO_WINDOW_S = 8.0''')

sub('tests/test_gauge_pressure.py',
    '''    def test_a_gap_restarts_the_continuous_window(self):''',
    '''    def test_reconnect_starts_a_new_zero(self):
        # Reconnecting counts as connecting: the frozen zero must be dropped.
        engine = self._engine()
        engine.ZERO_WINDOW_S = 0.0
        engine._capture_zero("d1", 14.0)
        engine._capture_zero("d1", 14.0)          # frozen at 14.0
        engine._reset_zero("d1")
        engine._capture_zero("d1", 15.0)
        self.assertAlmostEqual(engine._capture_zero("d1", 15.2), 15.1, places=4)

    def test_a_gap_restarts_the_continuous_window(self):''')
print('reconnect re-takes zero')
