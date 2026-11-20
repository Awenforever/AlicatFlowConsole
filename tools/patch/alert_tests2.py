
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_alerts.py')
t = p.read_text(encoding='utf-8')
before = t.count('gas="N2"')
t = t.replace('self._state(gas="N2")', 'self._state(status=("ADC",))')
t = t.replace('_state(gas="N2")', '_state(status=("ADC",))')
p.write_text(t, encoding='utf-8')
print('remaining gas=N2 uses:', before, '->', t.count('gas="N2"'))
