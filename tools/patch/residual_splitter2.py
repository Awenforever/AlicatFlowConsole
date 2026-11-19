from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
start = t.index('    def _balance_splitter(self) -> None:')
end_marker = '        QTimer.singleShot(400, self._log_geometry_once)'
end = t.index(end_marker, start) + len(end_marker)
chunk = t[start:end]
t = t[:start].rstrip() + chr(10) + chr(10) + t[end:].lstrip(chr(10))
chunk_clean = chunk.replace('        from PySide6.QtCore import QTimer' + chr(10), '')
wrapped = chr(10).join([
    chunk_clean,
    '',
    '    def showEvent(self, event) -> None:  # noqa: N802 - Qt API',
    '        super().showEvent(event)',
    '        QTimer.singleShot(0, self._balance_splitter)',
    '        QTimer.singleShot(400, self._log_geometry_once)',
    '',
])
anchor = '    def show_help(self) -> None:'
assert anchor in t, 'show_help anchor'
t = t.replace(anchor, wrapped + anchor, 1)
p.write_text(t, encoding='utf-8')
print('moved to MainWindow')