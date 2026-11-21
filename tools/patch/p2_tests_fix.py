
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'tests' / 'test_frame_noise.py'
t = p.read_text(encoding='utf-8')
t = t.replace('DeviceConfig(id="d", unit_id="B")',
              'DeviceConfig(id="d", unit_id="B", label="B", gas="CH4", port_id="COM1")')
t = t.replace('DeviceConfig(id="d", unit_id="A")',
              'DeviceConfig(id="d", unit_id="A", label="A", gas="He", port_id="COM1")')
p.write_text(t, encoding='utf-8')
print('dialect test device config fixed')
