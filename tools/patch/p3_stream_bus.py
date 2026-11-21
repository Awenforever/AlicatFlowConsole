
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


# parser for the streaming frame: same fields, no unit id prefix
sub('alicat_console/protocol.py',
    'def format_frame(unit_id: str, pressure: float, temperature: float,',
    '''def parse_stream_frame(line: str, unit_id: str,
                       setpoint_index: int = 4) -> Frame:
    """Parse a streaming frame.

    In streaming mode the unit drops its address prefix, because only one
    device may stream per port; the caller knows which unit it asked.
    """
    raw = (line or "").replace("\\x00", "").replace("\\r", " ")
    raw = raw.replace("\\n", " ").strip()
    if not raw:
        raise ProtocolError("空响应")
    if not raw.split()[0].startswith(("+", "-", ".")) and not raw[:1].isdigit():
        # a prefixed frame means the unit is still answering polls
        raise FrameNoiseError(f"不是流式帧：{raw[:80]!r}")
    return parse_frame(unit_id + " " + raw, unit_id, setpoint_index)


def format_frame(unit_id: str, pressure: float, temperature: float,''')

# bus: start/stop streaming with a mandatory restore
sub('alicat_console/bus.py',
    '    def detect_setpoint_dialect(self, device: DeviceConfig) -> str:',
    '''    def start_stream(self, device: DeviceConfig) -> None:
        """Put one unit into streaming mode (danger tier, always restored)."""
        t = self._transport(device)
        t.transact(f"{device.unit_id}@=@", retries=0)
        self._streaming.add(device.id)

    def stop_stream(self, device: DeviceConfig) -> None:
        """Restore the unit id after streaming; safe to call twice."""
        t = self._transport(device)
        try:
            t.transact(f"@@={device.unit_id}", retries=0)
        except Exception:
            # A second attempt costs nothing and is the only way back from a
            # unit that is still addressed as @.
            try:
                t.transact(f"@@={device.unit_id}", retries=0)
            except Exception:
                raise
        finally:
            self._streaming.discard(device.id)

    def streaming_devices(self) -> set[str]:
        return set(self._streaming)

    def detect_setpoint_dialect(self, device: DeviceConfig) -> str:''')

sub('alicat_console/bus.py',
    '        self.last_write_note = ""',
    '        self.last_write_note = ""\n        self._streaming: set[str] = set()')
print('streaming primitives added')
