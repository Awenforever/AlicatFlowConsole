# -*- coding: utf-8 -*-
from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'alicat_console' / 'protocol.py'
t = p.read_text(encoding='utf-8')
t = t.replace('match = re.match(r"\\s*(\\d+)v", str(firmware or ""), re.IGNORECASE)', 'match = re.search(r"(\\d+)\\s*v", str(firmware or ""), re.IGNORECASE)')
p.write_text(t, encoding='utf-8')
print('fps regex fixed')
