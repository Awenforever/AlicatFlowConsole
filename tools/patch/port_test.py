from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_control_port.py'
t = p.read_text(encoding='utf-8')
old = '        cls.port = 18765'
new = ('        # A fixed port collides with whatever else the machine runs' + chr(10) +
       '        # (DSH itself holds 18765 on invictus); let the OS pick a free one.' + chr(10) +
       '        with socket.socket() as probe:' + chr(10) +
       '            probe.bind(("127.0.0.1", 0))' + chr(10) +
       '            cls.port = probe.getsockname()[1]')
assert old in t
p.write_text(t.replace(old, new, 1), encoding='utf-8')
print('control port test uses an ephemeral port')