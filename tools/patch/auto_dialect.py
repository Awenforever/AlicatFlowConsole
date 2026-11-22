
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


sub('alicat_console/models.py',
    '''    setpoint_mode: str = "text"''',
    '''    # "auto" means: read VE on connect and let the instrument answer decide
    # between a plain text setpoint and a raw count.  Hard-coding "text" here
    # silently defeated that detection for every newly scanned device.
    setpoint_mode: str = "auto"''')

sub('tests/test_frame_noise.py',
    '''class DialectProbeTests(unittest.TestCase):''',
    '''class DialectDefaultTests(unittest.TestCase):
    def test_new_devices_default_to_auto(self):
        from alicat_console.models import DeviceConfig

        device = DeviceConfig(id="d", unit_id="A", label="A", gas="He",
                              port_id="COM1")
        self.assertEqual(device.setpoint_mode, "auto")


class DialectProbeTests(unittest.TestCase):''')
print('auto dialect default')
