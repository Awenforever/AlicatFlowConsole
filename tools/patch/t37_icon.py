from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'icons.py'
t = p.read_text(encoding='utf-8')
anchor = '    elif name == "fuel":'
assert anchor in t, 'fuel anchor'
block = chr(10).join([
    '    elif name == "help":',
    '        # A question mark in a circle: an "i" nameplate says "about this',
    '        # product", which is what the 关于 button is for.',
    '        p.setPen(_pen(color, 1.6))',
    '        p.drawEllipse(QRectF(2.8, 2.8, 12.4, 12.4))',
    '        p.setPen(_pen(color, 1.8))',
    '        hook = QPainterPath()',
    '        hook.moveTo(6.9, 7.2)',
    '        hook.cubicTo(6.9, 5.0, 11.2, 4.8, 11.2, 7.1)',
    '        hook.cubicTo(11.2, 8.6, 9.1, 8.7, 9.1, 10.3)',
    '        p.drawPath(hook)',
    '        p.setBrush(QColor(color))',
    '        p.setPen(Qt.NoPen)',
    '        p.drawEllipse(QPointF(9.1, 12.6), 1.02, 1.02)',
    '        p.setBrush(Qt.NoBrush)',
    '',
])
t = t.replace(anchor, block + anchor, 1)
p.write_text(t, encoding='utf-8')

mw = root / 'alicat_console' / 'ui' / 'main_window.py'
mt = mw.read_text(encoding='utf-8')
old = '        self.action_help.setIcon(icon("about"))'
new = '        self.action_help.setIcon(icon("help"))'
assert old in mt, 'help icon anchor'
mt = mt.replace(old, new, 1)
mw.write_text(mt, encoding='utf-8')
print('help icon added')