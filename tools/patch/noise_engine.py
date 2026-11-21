
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


def write(path, text):
    (ROOT / path).write_text(text, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, f"{path}: {old[:60]!r}"
    write(path, t.replace(old, new, 1))


sub('alicat_console/engine.py',
    '''    def _poll_one(self, device: DeviceConfig, initial: bool = False,
                  warnings: list[str] | None = None) -> DeviceSnapshot:
        old = self.snapshots.get(device.id) or DeviceSnapshot(device.id, device.unit_id)
        t0 = time.monotonic()
        try:''',
    '''    NOISE_RETRIES = 2
    NOISE_BEFORE_OFFLINE = 3

    def _noise_streak(self, device_id: str) -> int:
        return self._noise_counts.get(device_id, 0)

    def _note_noise(self, device: DeviceConfig, exc: Exception,
                    old: DeviceSnapshot) -> DeviceSnapshot:
        """Keep the device online through a damaged frame.

        Treating one flipped byte as a dropout is what makes a console look
        like it "randomly lost a healthy device": the operator sees a grey
        card and has no idea why.  A damaged frame keeps the last good values,
        shows a transient note and is retried immediately.
        """
        count = self._noise_counts.get(device.id, 0) + 1
        self._noise_counts[device.id] = count
        if count >= self.NOISE_BEFORE_OFFLINE:
            raise exc  # the caller turns this into a real dropout
        note = f"响应噪声（{count}/{self.NOISE_BEFORE_OFFLINE}）：{exc}"
        snap = replace(old, error=note, online=bool(old.online),
                       retry_count=old.retry_count)
        self.snapshots[device.id] = snap
        return snap

    def _poll_one(self, device: DeviceConfig, initial: bool = False,
                  warnings: list[str] | None = None) -> DeviceSnapshot:
        old = self.snapshots.get(device.id) or DeviceSnapshot(device.id, device.unit_id)
        t0 = time.monotonic()
        try:''')

sub('alicat_console/engine.py',
    '''            self.snapshots[device.id] = snap
            self._retry_state.pop(device.id, None)''',
    '''            self.snapshots[device.id] = snap
            self._noise_counts.pop(device.id, None)
            self._retry_state.pop(device.id, None)''')

sub('alicat_console/engine.py',
    '''        except Exception as exc:
            latency = (time.monotonic() - t0) * 1000.0''',
    '''        except FrameNoiseError as exc:
            # One damaged frame: keep the reading, try again right away.
            for _attempt in range(self.NOISE_RETRIES):
                try:
                    frame = self.bus.poll_device(device)
                except FrameNoiseError as again:
                    exc = again
                    continue
                except Exception:
                    break
                snap = self._snap_from_frame(
                    device, frame, (time.monotonic() - t0) * 1000.0)
                self.snapshots[device.id] = snap
                self._noise_counts.pop(device.id, None)
                self._retry_state.pop(device.id, None)
                return snap
            return self._note_noise(device, exc, old)
        except Exception as exc:
            latency = (time.monotonic() - t0) * 1000.0''')
print('engine tolerates transient frame noise')
