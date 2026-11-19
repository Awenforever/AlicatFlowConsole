from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
c = root / 'alicat_console' / 'ui' / 'components.py'
t = c.read_text(encoding='utf-8')

old = '        self.setAttribute(Qt.WA_ShowWithoutActivating, True)'
assert old in t, 'attr anchor'
new = chr(10).join([
    '        self.setAttribute(Qt.WA_ShowWithoutActivating, True)',
    '        # Paint the background ourselves and pin the palette: a popup that',
    '        # loses its stylesheet on a re-parent turns into a black rectangle,',
    '        # which is exactly how an unreadable hint appeared on the rig.',
    '        self.setAttribute(Qt.WA_StyledBackground, True)',
    '        palette = self.palette()',
    '        palette.setColor(QPalette.Window, QColor("#FFFFFF"))',
    '        palette.setColor(QPalette.Base, QColor("#FFFFFF"))',
    '        palette.setColor(QPalette.WindowText, QColor("#344054"))',
    '        palette.setColor(QPalette.Text, QColor("#344054"))',
    '        self.setPalette(palette)',
    '        self.setAutoFillBackground(True)',
])
t = t.replace(old, new, 1)

old2 = '        if owner is None:' + chr(10) + '            return'
assert old2 in t, 'owner anchor'
new2 = chr(10).join([
    '        if owner is None:',
    '            # Never drop a hint silently: fall back to the last active',
    '            # window so the operator still sees it.',
    '            owner = QApplication.activeWindow()',
    '        if owner is None:',
    '            visible = [w for w in QApplication.topLevelWidgets() if w.isVisible()]',
    '            owner = visible[0] if visible else None',
    '        if owner is None:',
    '            return',
])
t = t.replace(old2, new2, 1)
c.write_text(t, encoding='utf-8')
print('popup palette pinned, owner fallback added')