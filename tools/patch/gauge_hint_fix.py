from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/decode') if False else Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
broken = chr(10).join([
    '        if not self.toolTip():',
    '            # Never let Qt draw this one: the platform tooltip renders as a',
    '        # black box over the reading.  The hint is shown by our own popup',
    '        # from the hover events below.',
    '        self._hint = "主仪表盘：设定值居中，端点随实际值自动展开"',
    '        self.setToolTip("")',
    '        self.setMouseTracking(True)',
    '        self.setAttribute(Qt.WA_Hover, True)',
])
assert broken in t, 'broken anchor'
fixed = chr(10).join([
    '        # Never let Qt draw this one: the platform tooltip renders as a',
    '        # black box over the reading.  The hint is shown by our own popup',
    '        # from the hover events below.',
    '        self._hint = "主仪表盘：设定值居中，端点随实际值自动展开"',
    '        self.setToolTip("")',
    '        self.setMouseTracking(True)',
    '        self.setAttribute(Qt.WA_Hover, True)',
])
t = t.replace(broken, fixed, 1)
p.write_text(t, encoding='utf-8')
print('indentation repaired')