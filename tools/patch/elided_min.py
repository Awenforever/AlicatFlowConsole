from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
c = root / 'alicat_console' / 'ui' / 'components.py'
t = c.read_text(encoding='utf-8')
anchor = 'class AdaptiveLabel(ElidedLabel):'
assert anchor in t, 'adaptive class anchor'
addition = chr(10).join([
    '    def minimumSizeHint(self):  # noqa: N802 - Qt API',
    '        """An elided label may shrink to nothing.',
    '',
    '        Without this a plain QLabel keeps its text width as a hard',
    '        minimum, so the row squeezed whatever sat beside it - the',
    '        temperature reading - instead of eliding the long identity it',
    '        was there to compress.',
    '        """',
    '        hint = super().minimumSizeHint()',
    '        hint.setWidth(0)',
    '        return hint',
    '',
    '',
])
t = t.replace(anchor, addition + anchor, 1)
c.write_text(t, encoding='utf-8')
print('ElidedLabel can shrink')