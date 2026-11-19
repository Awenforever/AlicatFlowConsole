from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
anchor = '    def paintEvent(self, _event) -> None:' + chr(10) + '        painter = QPainter(self)'
assert anchor in t, 'paint anchor'
handlers = chr(10).join([
    '    def _hint_widget(self):',
    '        app = QApplication.instance()',
    '        controller = getattr(app, "_flat_tooltip_controller", None)',
    '        return getattr(controller, "popup", None) if controller else None',
    '',
    '    def enterEvent(self, event) -> None:  # noqa: N802 - Qt API',
    '        super().enterEvent(event)',
    '        popup = self._hint_widget()',
    '        if popup is not None and self.toolTip():',
    '            popup.show_text(self.toolTip(), QCursor.pos())',
    '',
    '    def leaveEvent(self, event) -> None:  # noqa: N802 - Qt API',
    '        popup = self._hint_widget()',
    '        if popup is not None:',
    '            popup.hide_now()',
    '        super().leaveEvent(event)',
    '',
])
t = t.replace(anchor, handlers + anchor, 1)
old = '        self.setToolTip("主仪表盘：设定值居中，端点随实际值自动展开")'
assert old in t, 'tooltip line'
new = chr(10).join([
    '        self.setToolTip("主仪表盘：设定值居中，端点随实际值自动展开")',
    '        self.setAttribute(Qt.WA_Hover, True)',
    '        self.setMouseTracking(True)',
])
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('gauge shows the flat popup on enter')