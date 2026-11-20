
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\persist_probe.py')
t = p.read_text(encoding='utf-8')
t = t.replace('first.resize(1500, 820)', 'first.resize(760, 700)', 1)
t = t.replace('first.main_split.setSizes([700, 780])', 'first.main_split.setSizes([300, 460])', 1)
t = t.replace('print("restored size matches:", (second.width(), second.height()) == (1500, 820))',
              'print("restored size matches:", (second.width(), second.height()) == (760, 700),\n'
              '      "split matches:", second.main_split.sizes() == [300, 460])', 1)
p.write_text(t, encoding='utf-8')
print('probe uses on-screen geometry')
