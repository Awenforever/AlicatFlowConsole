from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')

# 1. blocker class in components.py
c = root / 'alicat_console' / 'ui' / 'components.py'
t = c.read_text(encoding='utf-8')
anchor = 'class TooltipController(QObject):'
assert anchor in t, 'controller class anchor'
blocker = chr(10).join([
    'class NativeToolTipBlocker(QObject):',
    '"""Stop Qt from ever drawing its own tooltip.',
',
    '    The platform tooltip ignores the stylesheet under a dark system theme',
    '    and comes out as a black box over the reading.  Every hint goes',
    '    through the flat popup instead.',
    '    """',
    '',
    '    def __init__(self, app):',
    '        super().__init__(app)',
    '        self._controller = getattr(app, "_flat_tooltip_controller", None)',
    '        self._seen = 0',
    '        app.installEventFilter(self)',
    '        logger.info("提示通道自检：自定义控制器=%s，原生提示拦截器=已安装",',
    '                    "有" if self._controller is not None else "无")',
    '',
    '    def eventFilter(self, obj, event):',
    '        if event.type() == QEvent.ToolTip:',
    '            self._seen += 1',
    '            if self._seen == 1:',
    '                logger.info("已拦截第一个原生提示事件（%s）",',
    '                            type(obj).__name__)',
    '            return True',
    '        return False',
    '',
    '',
])
t = t.replace(anchor, blocker + anchor, 1)
if 'logger = logging.getLogger' not in t:
    t = t.replace('import logging' + chr(10), 'import logging' + chr(10), 1)
    if 'import logging' not in t:
        t = t.replace('import time' + chr(10), 'import logging' + chr(10) + 'import time' + chr(10), 1)
    t = t.replace(anchor, 'logger = logging.getLogger(__name__)' + chr(10) + chr(10) + chr(10) + anchor, 1)
c.write_text(t, encoding='utf-8')

# 2. install in main() right after the stylesheet
a = root / 'alicat_console' / 'app.py'
ta = a.read_text(encoding='utf-8')
old = chr(10).join([
    '    install_popup_rounding(app)',
])
assert old in ta, 'bootstrap anchor'
new = chr(10).join([
    '    install_popup_rounding(app)',
    '    # Tooltips are ours from the first window on: the platform tooltip is',
    '    # a black box under a dark system theme and must never appear.',
    '    from .ui.components import NativeToolTipBlocker',
    '',
    '    app._tooltip_blocker = NativeToolTipBlocker(app)',
])
ta = ta.replace(old, new, 1)
a.write_text(ta, encoding='utf-8')
print('blocker added and installed')