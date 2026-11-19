from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '        self.setToolTip("主仪表盘：设定值居中，端点随实际值自动展开")'
assert old in t, 'gauge tooltip anchor'
new = chr(10).join([
    '        # Never let Qt draw this one: the platform tooltip renders as a',
    '        # black box over the reading.  The hint is shown by our own popup',
    '        # from the hover events below.',
    '        self._hint = "主仪表盘：设定值居中，端点随实际值自动展开"',
    '        self.setToolTip("")',
    '        self.setMouseTracking(True)',
    '        self.setAttribute(Qt.WA_Hover, True)',
])
t = t.replace(old, new, 1)

anchor = '    def paintEvent(self, _event) -> None:' + chr(10) + '        painter = QPainter(self)'
assert anchor in t, 'paint anchor'
handlers = chr(10).join([
    '    def _show_hint(self) -> None:',
    '        app = QApplication.instance()',
    '        controller = getattr(app, "_flat_tooltip_controller", None)',
    '        popup = getattr(controller, "popup", None) if controller else None',
    '        if popup is None or not self._hint:',
    '            return',
    '        popup.show_text(self._hint, QCursor.pos())',
    '',
    '    def _hide_hint(self) -> None:',
    '        app = QApplication.instance()',
    '        controller = getattr(app, "_flat_tooltip_controller", None)',
    '        popup = getattr(controller, "popup", None) if controller else None',
    '        if popup is not None:',
    '            popup.hide_now()',
    '',
    '    def enterEvent(self, event) -> None:  # noqa: N802 - Qt API',
    '        super().enterEvent(event)',
    '        self._show_hint()',
    '',
    '    def leaveEvent(self, event) -> None:  # noqa: N802 - Qt API',
    '        self._hide_hint()',
    '        super().leaveEvent(event)',
    '',
])
t = t.replace(anchor, handlers + anchor, 1)
p.write_text(t, encoding='utf-8')
print('gauge hint moved to our popup')