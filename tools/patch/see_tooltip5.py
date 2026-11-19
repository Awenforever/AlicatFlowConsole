from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
t = a.read_text(encoding='utf-8')
start = t.index('    def hover():')
end = t.index('    def capture():', start)
block = chr(10).join([
    '    def hover():',
    '        # Drive the popup through the same entry point a real hover uses,',
    '        # then photograph the composited screen.',
    '        from PySide6.QtCore import QPoint',
    '        text = "主仪表盘：设定值居中，端点随实际值自动展开"',
    '        report["hovered"] = text',
    '        controller = getattr(app, "_flat_tooltip_controller", None)',
    '        if controller is None:',
    '            report["hovered"] = "no controller"',
    '            QTimer.singleShot(100, finish)',
    '            return',
    '        controller.popup.show_text(text, QPoint(1050, 470))',
    '        QTimer.singleShot(900, capture)',
    '',
])
t = t[:start] + block + t[end:]
a.write_text(t, encoding='utf-8')
print('hover now drives the popup directly')