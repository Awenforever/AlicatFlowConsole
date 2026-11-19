from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

anchor = '    def _log_geometry_once(self) -> None:'
assert anchor in t, 'geometry anchor'
block = chr(10).join([
    '    def _balance_splitter(self) -> None:',
    '        """Give the device column a fixed share of the width.',
    '',
    '        Maximising redistributes the extra width by stretch factor, so a',
    '        window grown from 1380 to 1536 left the right column at its',
    '        minimum and the cards ran past the window edge.  Setting the',
    '        sizes once, proportional to the width, keeps both columns usable',
    '        on every screen.',
    '        """',
    '        if getattr(self, "_splitter_balanced", False):',
    '            return',
    '        split = getattr(self, "main_split", None)',
    '        if split is None or split.count() != 2:',
    '            return',
    '        self._splitter_balanced = True',
    '        width = max(1, split.width())',
    '        left = int(width * 0.52)',
    '        split.setSizes([left, max(1, width - left)])',
    '',
])
t = t.replace(anchor, block + anchor, 1)

old = '        QTimer.singleShot(400, self._log_geometry_once)'
assert old in t
new = ('        QTimer.singleShot(0, self._balance_splitter)' + chr(10) +
       '        QTimer.singleShot(400, self._log_geometry_once)')
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('splitter balancing added')