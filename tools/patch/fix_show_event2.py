from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
start = t.index('    def _balance_splitter(self) -> None:')
end = t.index('    def show_help(self) -> None:')
block = chr(10).join([
    '    def _balance_splitter(self) -> None:',
    '        """Give the device column a fixed share of the width."""',
    '        if getattr(self, "_splitter_dragged", False):',
    '            return',
    '        split = getattr(self, "main_split", None)',
    '        if split is None or split.count() != 2:',
    '            return',
    '        width = max(1, split.width())',
    '        if abs(width - getattr(self, "_split_balanced_width", 0)) < 8:',
    '            return',
    '        self._split_balanced_width = width',
    '        left = int(width * 0.52)',
    '        self._balancing = True',
    '        try:',
    '            split.setSizes([left, max(1, width - left)])',
    '        finally:',
    '            self._balancing = False',
    '',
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
    '',
])
t = t[:start] + block + t[end:]
p.write_text(t, encoding='utf-8')
print('splitter block rewritten cleanly')