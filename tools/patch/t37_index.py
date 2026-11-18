from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'help_dialog.py'
t = p.read_text(encoding='utf-8')
old = chr(10).join([
    'QListWidget#helpIndex::item {',
    '    height: 30px; border-radius: 7px; padding-left: 8px;',
    '    color: #475467; font-size: 12px;',
    '}',
    'QListWidget#helpIndex::item:selected { background: #EEF4FF; color: #1D4ED8; }',
])
new = chr(10).join([
    'QListWidget#helpIndex::item {',
    '    height: 26px; border-radius: 6px; padding-left: 8px;',
    '    margin: 1px 2px; color: #475467; font-size: 12px;',
    '}',
    'QListWidget#helpIndex::item:selected {',
    '    background: #EEF4FF; color: #1D4ED8;',
    '}',
])
assert old in t, 'item qss anchor'
t = t.replace(old, new, 1)
old2 = '        self.index.setFixedWidth(168)'
new2 = chr(10).join([
    '        self.index.setFixedWidth(180)',
    '        self.index.setSpacing(0)',
    '        self.index.setUniformItemSizes(True)',
])
assert old2 in t, 'index width anchor'
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('help index spacing tightened')