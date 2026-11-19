from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

old = chr(10).join([
    '        # Never let Qt draw this one: the platform tooltip renders as a',
    '        # black box over the reading.  The hint is shown by our own popup',
    '        # from the hover events below.',
    '        self._hint = "主仪表盘：设定值居中，端点随实际值自动展开"',
    '        self.setToolTip("")',
    '        self.setMouseTracking(True)',
    '        self.setAttribute(Qt.WA_Hover, True)',
])
assert old in t, 'gauge block anchor'
new = '        self.setToolTip("主仪表盘：设定值居中，端点随实际值自动展开")'
t = t.replace(old, new, 1)

start = t.index('    def _show_hint(self) -> None:')
end = t.index('    def paintEvent(self, _event) -> None:', start)
t = t[:start] + t[end:]
p.write_text(t, encoding='utf-8')
print('gauge hint restored to the shared channel')