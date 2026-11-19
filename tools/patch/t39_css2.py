from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'theme.py'
t = p.read_text(encoding='utf-8')
bad_start = t.index('# Any hint that still goes through Qt')
bad_end = t.index('GLASS_STYLE = """', bad_start)
block = t[bad_start:bad_end]
t = t[:bad_start] + t[bad_end:]
body = block.replace('QToolTip {', '    QToolTip {')
body = chr(10).join(('    ' + line) if line and not line.startswith('    QToolTip') else line
                     for line in body.split(chr(10)))
marker = 'GLASS_STYLE = """'
idx = t.index(marker) + len(marker)
t = t[:idx] + chr(10) + body.rstrip() + t[idx:]
p.write_text(t, encoding='utf-8')
print('moved into the string')