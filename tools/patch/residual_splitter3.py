from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
dup = chr(10).join([
    '    def showEvent(self, event) -> None:  # noqa: N802 - Qt API',
    '        super().showEvent(event)',
    '        QTimer.singleShot(0, self._balance_splitter)',
    '        QTimer.singleShot(400, self._log_geometry_once)',
])
assert t.count(dup) == 2, t.count(dup)
t = t.replace(dup + chr(10) + dup, dup, 1)
t = t.replace('                panels.append(                    f"{widget.__class__.__name__}:{widget.width()}"',
              '                panels.append(' + chr(10) +
              '                    f"{widget.__class__.__name__}:{widget.width()}"', 1)
t = t.replace('        )' + chr(10) + '    def showEvent', '        )' + chr(10) + chr(10) + '    def showEvent', 1)
p.write_text(t, encoding='utf-8')
print('duplicate removed')