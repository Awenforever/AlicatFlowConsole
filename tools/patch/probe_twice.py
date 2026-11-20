
from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\offline_headers.py')
t = p.read_text(encoding='utf-8')
t = t.replace('''        card.update_snapshot(snap, 0.0)
        for _ in range(4):
            app.processEvents()''',
'''        card.update_snapshot(snap, 0.0)
        for _ in range(4):
            app.processEvents()
        card.update_snapshot(snap, 0.0)
        for _ in range(4):
            app.processEvents()''')
p.write_text(t, encoding='utf-8')
print('probe updates twice')
