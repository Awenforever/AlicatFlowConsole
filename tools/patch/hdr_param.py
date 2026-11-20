
import re
from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\offline_headers.py')
t = p.read_text(encoding='utf-8')
t = t.replace('card.setFixedSize(300, 190)', 'card.setFixedSize(WIDTH, 190)')
t = t.replace('for online in (False, True):', 'WIDTH = int(sys.argv[1]) if len(sys.argv) > 1 else 300\nfor online in (False, True):')
t = t.replace('p.drawPixmap(10 + (index % 2) * 310, 10 + (index // 2) * 200, card.grab())',
              'p.drawPixmap(10 + (index % 2) * (WIDTH + 10), 10 + (index // 2) * 200, card.grab())')
t = t.replace('img = QImage(310 * 2 + 10, 200 * 2 + 10, QImage.Format_ARGB32)',
              'img = QImage((WIDTH + 10) * 2 + 10, 200 * 2 + 10, QImage.Format_ARGB32)')
t = t.replace('os.path.join(ROOT, "runtime", "offline-headers.png")',
              'os.path.join(ROOT, "runtime", "offline-headers-%d.png" % WIDTH)')
p.write_text(t, encoding='utf-8')
print('parametrised')
