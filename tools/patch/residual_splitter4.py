from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

old = chr(10).join([
    '        if getattr(self, "_splitter_balanced", False):',
    '            return',
    '        split = getattr(self, "main_split", None)',
    '        if split is None or split.count() != 2:',
    '            return',
    '        self._splitter_balanced = True',
    '        width = max(1, split.width())',
    '        left = int(width * 0.52)',
    '        split.setSizes([left, max(1, width - left)])',
])
assert old in t, 'balance body anchor'
new = chr(10).join([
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
    '        split.setSizes([left, max(1, width - left)])',
])
t = t.replace(old, new, 1)

# remember user drags so a manual ratio is never overridden
hook = '        self._splitter_settle.timeout.connect(self._end_splitter_drag)'
assert hook in t, 'splitter settle anchor'
extra = hook + chr(10) + chr(10).join([
    '        self._splitter_dragged = False',
    '        self.main_split.splitterMoved.connect(self._note_splitter_drag)',
])
t = t.replace(hook, extra, 1)

methods = chr(10).join([
    '    def _note_splitter_drag(self, *_args) -> None:',
    '        """A hand-set ratio wins over the automatic balance."""',
    '        if getattr(self, "_balancing", False):',
    '            return',
    '        self._splitter_dragged = True',
    '',
])
anchor2 = '    def showEvent(self, event) -> None:  # noqa: N802 - Qt API'
assert anchor2 in t
t = t.replace(anchor2, methods + anchor2, 1)

# rebalance after the window settles and on later resizes
old_show = chr(10).join([
    '        super().showEvent(event)',
    '        QTimer.singleShot(0, self._balance_splitter)',
    '        QTimer.singleShot(400, self._log_geometry_once)',
])
assert old_show in t, 'show body anchor'
new_show = chr(10).join([
    '        super().showEvent(event)',
    '        QTimer.singleShot(0, self._balance_splitter)',
    '        QTimer.singleShot(400, self._balance_splitter)',
    '        QTimer.singleShot(900, self._balance_splitter)',
    '        QTimer.singleShot(400, self._log_geometry_once)',
])
t = t.replace(old_show, new_show, 1)
p.write_text(t, encoding='utf-8')
print('splitter rebalances until settled')