from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
dup = chr(10).join([
    '    def showEvent(self, event) -> None:  # noqa: N802 - Qt API',
    '        super().showEvent(event)',
    '        QTimer.singleShot(0, self._balance_splitter)',
])
assert t.count(dup) == 1, t.count(dup)
fixed = chr(10).join([
    '    def _note_splitter_drag(self, *_args) -> None:',
    '        """A hand-set ratio wins over the automatic balance."""',
    '        if getattr(self, "_balancing", False):',
    '            return',
    '        self._splitter_dragged = True',
    '',
    '    def showEvent(self, event) -> None:  # noqa: N802 - Qt API',
    '        super().showEvent(event)',
    '        QTimer.singleShot(0, self._balance_splitter)',
    '        QTimer.singleShot(400, self._balance_splitter)',
    '        QTimer.singleShot(900, self._balance_splitter)',
])
t = t.replace(dup, fixed, 1)
t = t.replace('        self._balancing = False' + chr(10) + '    def showEvent',
              '        self._balancing = False' + chr(10) + chr(10) + '    def showEvent', 1)
p.write_text(t, encoding='utf-8')
print('single showEvent restored with drag note')