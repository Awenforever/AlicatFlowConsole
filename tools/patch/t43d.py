from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
c = root / 'alicat_console' / 'ui' / 'components.py'
t = c.read_text(encoding='utf-8')
start = t.index('    def eventFilter(self, obj, event):', t.index('class NativeToolTipBlocker'))
end = t.index('class TooltipController(QObject):', start)
body = chr(10).join([
    '    def eventFilter(self, obj, event):',
    '        if event.type() != QEvent.ToolTip:',
    '            return False',
    '        # Swallow the platform tooltip and answer with the flat popup, so',
    '        # no hint can ever be drawn by the system theme.',
    '        self._seen += 1',
    '        app = QApplication.instance()',
    '        controller = getattr(app, "_flat_tooltip_controller", None)',
    '        if self._seen == 1:',
    '            logger.info("已拦截第一个原生提示事件（%s）；自定义控制器=%s",',
    '                        type(obj).__name__,',
    '                        "有" if controller is not None else "无")',
    '        if controller is not None:',
    '            try:',
    '                widget = event.widget() if hasattr(event, "widget") else obj',
    '                text = controller._text_at(event.globalPos(), widget)',
    '                if text and not controller._suspended:',
    '                    controller.popup.show_text(text, event.globalPos())',
    '            except Exception:',
    '                pass',
    '        return True',
    '',
    '',
])
t = t[:start] + body + t[end:]
c.write_text(t, encoding='utf-8')
print('blocker now answers with the flat popup')