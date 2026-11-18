from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'help_dialog.py'
t = p.read_text(encoding='utf-8')
old = chr(10).join([
    'QListWidget#helpIndex::item {',
    '    height: 26px; border-radius: 6px; padding-left: 8px;',
    '    margin: 1px 2px; color: #475467; font-size: 12px;',
    '}',
])
new = chr(10).join([
    'QListWidget#helpIndex::item {',
    '    border-radius: 6px; padding: 5px 8px; margin: 2px 3px;',
    '    color: #475467; font-size: 12px;',
    '}',
])
assert old in t, 'item qss anchor'
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('index items size from padding')