from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'theme.py'
t = p.read_text(encoding='utf-8')
start = t.index('# Any hint that still goes through Qt')
end = t.index('GLASS_STYLE = """', start)
t = t[:start] + t[end:]
p.write_text(t, encoding='utf-8')
print('redundant rule removed')