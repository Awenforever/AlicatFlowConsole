from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = chr(10).join([
    '        self._split_balanced_width = width',
    '        left = int(width * 0.52)',
    '        split.setSizes([left, max(1, width - left)])',
])
assert old in t, 'setSizes anchor'
new = chr(10).join([
    '        self._split_balanced_width = width',
    '        left = int(width * 0.52)',
    '        # setSizes emits splitterMoved, which would otherwise be read as a',
    '        # user drag and disable the balance for the rest of the session.',
    '        self._balancing = True',
    '        try:',
    '            split.setSizes([left, max(1, width - left)])',
    '        finally:',
    '            self._balancing = False',
])
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('balancing guard added')