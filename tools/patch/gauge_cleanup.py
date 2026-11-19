from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
start = t.index('    def _hint_widget(self):')
end = t.index('    def paintEvent(self, _event) -> None:', start)
t = t[:start] + t[end:]
t = t.replace('        self.setAttribute(Qt.WA_Hover, True)' + chr(10) + '        self.setMouseTracking(True)' + chr(10), '', 1)
p.write_text(t, encoding='utf-8')
print('dead hover handlers removed')