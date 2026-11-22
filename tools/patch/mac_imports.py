
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
files = [
    'alicat_console/ui/dialogs.py',
    'alicat_console/ui/device_dialog.py',
    'alicat_console/ui/diagnostics_dialog.py',
    'alicat_console/ui/help_dialog.py',
]
IMPORT = 'from .mac_chrome import MacDialog'
for rel in files:
    path = ROOT / rel
    lines = path.read_text(encoding='utf-8').split(chr(10))
    lines = [line for line in lines if line.strip() != IMPORT]
    insert_at = None
    for index, line in enumerate(lines):
        if line.startswith('from PySide6.QtWidgets import'):
            if line.rstrip().endswith('('):
                depth = 1
                cursor = index + 1
                while cursor < len(lines) and depth > 0:
                    depth += lines[cursor].count('(') - lines[cursor].count(')')
                    cursor += 1
                insert_at = cursor
            else:
                insert_at = index + 1
            break
    if insert_at is None:
        insert_at = 0
    lines.insert(insert_at, IMPORT)
    path.write_text(chr(10).join(lines), encoding='utf-8')
    print('fixed', rel)
