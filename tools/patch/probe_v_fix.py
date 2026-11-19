from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'tools' / 'probe_velocity2.py'
t = p.read_text(encoding='utf-8')
t = t.replace('    device = cfg.devices[0]', '    device = cfg.devices[0]' + chr(10) + '    device.pipe_diameter_mm = 3.18', 1)
p.write_text(t, encoding='utf-8')
print('diameter set in probe')