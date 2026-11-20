
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\fit_probe.py')
t = p.read_text(encoding='utf-8')
t = t.replace('for size in ((1120, 700), (1250, 760), (1400, 800)):',
              'for size in ((900, 700), (1000, 700), (1120, 700), (1250, 760)):', 1)
p.write_text(t, encoding='utf-8')
print('probe narrow windows')
