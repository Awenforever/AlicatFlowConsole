from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'linkcheck.py'
t = p.read_text(encoding='utf-8')
t = t.replace('    """' + chr(10) + '    """Open each port, listen, then poll the given units."""' + chr(10), '    """' + chr(10), 1)
p.write_text(t, encoding='utf-8')
print('stray docstring removed')