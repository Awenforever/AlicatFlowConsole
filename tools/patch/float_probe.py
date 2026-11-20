
from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\float_check.py')
t = p.read_text(encoding='utf-8')
t = t.replace('''    card.update_snapshot(snap, 0.0)
    for _ in range(4):
        app.processEvents()
    return card''',
'''    card.update_snapshot(snap, 0.0)
    for _ in range(4):
        app.processEvents()
    # A live card is refreshed 4x a second: the second poll is what a real
    # tile sees right after layout.
    card.update_snapshot(snap, 0.0)
    for _ in range(4):
        app.processEvents()
    return card''')
p.write_text(t, encoding='utf-8')
print('probe simulates a second poll')
