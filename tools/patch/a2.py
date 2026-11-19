from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '        self.setToolTip("主仪表盘：设定值居中，端点随实际值自动展开")' + chr(10)
assert old in t, 'gauge tooltip line'
t = t.replace(old, '', 1)
p.write_text(t, encoding='utf-8')
print('gauge hint removed')