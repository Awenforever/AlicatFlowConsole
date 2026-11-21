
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


# transport: a partial line is an error, and the buffer must not poison the
# next poll; an echoed command is skipped instead of being parsed as data
sub('alicat_console/transport.py',
    '''        if not data:
            raise TransportError(f"等待响应超时（{timeout_s:.2f}s）")''',
    '''        if not data:
            raise TransportError(f"等待响应超时（{timeout_s:.2f}s）")
        if not saw_terminator:
            # Half a frame is worse than none: parsing it would invent values
            # from the fields that happened to arrive.
            try:
                self.ser.reset_input_buffer()
            except Exception:
                pass
            raise TransportError(
                f"响应不完整（收到 {len(data)} 字节但没有结束符）")''')

# engine: one noisy frame is a retry, not a dropout
sub('alicat_console/engine.py',
    'from .errors import TransportError',
    'from .errors import TransportError\nfrom .protocol import FrameNoiseError')
print('transport and engine imports patched')
