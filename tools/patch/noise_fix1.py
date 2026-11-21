
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


def write(path, text):
    (ROOT / path).write_text(text, encoding='utf-8')


# protocol: CR/LF are separators, not noise; resync first
t = read('alicat_console/protocol.py')
old = '''    raw = (line or "").replace("\\x00", "").strip()
    if not raw:
        raise ProtocolError("空响应")
    # A cheap USB bridge can flip bytes inside a frame.  Anything outside
    # printable ASCII means the line was damaged on the way in.
    if any(not (0x20 <= ord(ch) <= 0x7E) for ch in raw):
        raise FrameNoiseError(f"响应含不可打印字节：{raw[:80]!r}")
    raw = _resync(raw, expected_unit)'''
assert old in t, 'parser head'
new = '''    raw = (line or "").replace("\\x00", "").strip()
    if not raw:
        raise ProtocolError("空响应")
    # Line endings are separators between echoed lines, not noise.
    raw = raw.replace("\\r", " ").replace("\\n", " ").strip()
    raw = _resync(raw, expected_unit)
    # A cheap USB bridge can flip bytes inside a frame.  Anything outside
    # printable ASCII means the line was damaged on the way in.
    if any(not (0x20 <= ord(ch) <= 0x7E) for ch in raw):
        raise FrameNoiseError(f"响应含不可打印字节：{raw[:80]!r}")'''
write('alicat_console/protocol.py', t.replace(old, new, 1))

# the test builds the engine with its bus, as the app does
p = read('tests/test_frame_noise.py')
p = p.replace('''        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        engine = Engine(cfg)
        device = cfg.devices[0]
        calls = {"n": 0}

        class Bus:
            def poll_device(self, dev):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise FrameNoiseError("位翻转")
                return parse_frame(GOOD, dev.unit_id)

        engine.bus = Bus()''',
'''        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        device = cfg.devices[0]
        calls = {"n": 0}

        class Bus:
            def poll_device(self, dev):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise FrameNoiseError("位翻转")
                return parse_frame(GOOD, dev.unit_id)

        engine = Engine(cfg, Bus())''')
write('tests/test_frame_noise.py', p)
print('parser line handling and test fixed')
