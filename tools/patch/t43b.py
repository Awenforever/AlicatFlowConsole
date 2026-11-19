from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
c = root / 'alicat_console' / 'ui' / 'components.py'
t = c.read_text(encoding='utf-8')
if 'import logging' not in t:
    t = t.replace('import time', 'import logging' + chr(10) + 'import time', 1)
if 'logger = logging.getLogger' not in t:
    t = t.replace('from .theme import BADGE' + chr(10),
                  'from .theme import BADGE' + chr(10) + chr(10) + 'logger = logging.getLogger(__name__)' + chr(10), 1)
blocker_src = "class NativeToolTipBlocker(QObject):\n    \"\"\"Stop Qt from ever drawing its own tooltip.\n\n    The platform tooltip ignores the stylesheet under a dark system theme and\n    comes out as a black box over the reading.  Every hint goes through the\n    flat popup instead.\n    \"\"\"\n\n    def __init__(self, app):\n        super().__init__(app)\n        self._controller = getattr(app, \"_flat_tooltip_controller\", None)\n        self._seen = 0\n        app.installEventFilter(self)\n        logger.info(\"提示通道自检：自定义控制器=%s，原生提示拦截器=已安装\",\n                    \"有\" if self._controller is not None else \"无\")\n\n    def eventFilter(self, obj, event):\n        if event.type() == QEvent.ToolTip:\n            self._seen += 1\n            if self._seen == 1:\n                logger.info(\"已拦截第一个原生提示事件（%s）\",\n                            type(obj).__name__)\n            return True\n        return False\n\n"
anchor = 'class TooltipController(QObject):'
assert anchor in t, 'controller anchor'
assert 'class NativeToolTipBlocker' not in t, 'already inserted'
t = t.replace(anchor, blocker_src + chr(10) + anchor, 1)
c.write_text(t, encoding='utf-8')

a = root / 'alicat_console' / 'app.py'
ta = a.read_text(encoding='utf-8')
old = '    install_popup_rounding(app)' + chr(10)
assert old in ta, 'bootstrap anchor'
new = old + chr(10).join([
    '    # Tooltips are ours from the first window on: the platform tooltip is',
    '    # a black box under a dark system theme and must never appear.',
    '    from .ui.components import NativeToolTipBlocker',
    '',
    '    app._tooltip_blocker = NativeToolTipBlocker(app)',
]) + chr(10)
ta = ta.replace(old, new, 1)
a.write_text(ta, encoding='utf-8')
print('blocker inserted')