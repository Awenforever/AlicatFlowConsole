from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'tools' / 'probe_tooltip_in_window.py'
t = p.read_text(encoding='utf-8')
old = chr(10).join([
    'gauge = None',
    'for child in win.findChildren(QWidget):',
    '    if child.__class__.__name__ == "FlowGauge":',
    '        gauge = child',
    '        break',
])
assert old in t, 'loop anchor'
new = chr(10).join([
    'gauge = None',
    'for child in win.findChildren(QWidget):',
    '    if "主仪表盘" in (child.toolTip() or ""):',
    '        gauge = child',
    '        break',
])
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe targets by tooltip text')