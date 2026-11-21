
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'tools' / 'supervisor' / 'supervisor-task.xml'
t = p.read_text(encoding='utf-8')
t = t.replace('<Interval>PT1M</Interval><Duration>PT0S</Duration>',
              '<Interval>PT1M</Interval><Duration>P1D</Duration>')
p.write_text(t, encoding='utf-8')
print('task xml duration fixed')
