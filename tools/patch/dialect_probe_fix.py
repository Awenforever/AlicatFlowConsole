from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'runtime' / 'dialect_probe.py'
t = p.read_text(encoding='utf-8')
t = t.replace('SimulatorBus(cfg)', 'SimulatorBus(cfg.devices)')
p.write_text(t, encoding='utf-8')
print('probe fixed')