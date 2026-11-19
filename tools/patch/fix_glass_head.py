from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'theme.py'
t = p.read_text(encoding='utf-8')
marker = 'GLASS_STYLE = """'
i = t.index(marker) + len(marker)
rest = t[i:]
first_rule = rest.index('    * { font-family')
if first_rule > 0:
    t = t[:i] + rest[first_rule:]
p.write_text(t, encoding='utf-8')
print('stray block removed:', first_rule, 'chars')