from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'theme.py'
t = p.read_text(encoding='utf-8')
marker = 'GLASS_STYLE = """'
assert marker in t
rule = chr(10).join([
    '# Any hint that still goes through Qt\'s own tooltip must look like the',
    '# flat popup, not like a dark OS bubble: MainWindow swaps the application',
    '# stylesheet for GLASS_STYLE, so the rule has to live here as well.',
    'QToolTip {',
    '    background-color: #FFFFFF; color: #344054;',
    '    border: 1px solid #DDE3EC; border-radius: 6px;',
    '    padding: 2px 6px; margin: 0px; font-size: 11px;',
    '}',
    '',
    '',
])
t = t.replace(marker, rule + marker, 1)
p.write_text(t, encoding='utf-8')
print('QToolTip rule added to GLASS_STYLE')