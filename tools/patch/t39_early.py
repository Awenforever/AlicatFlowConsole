from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
t = a.read_text(encoding='utf-8')
old = '    app = QApplication.instance() or QApplication([])'
count = t.count(old)
assert count >= 1, 'app anchor'
new = chr(10).join([
    '    app = QApplication.instance() or QApplication([])',
    '    _install_tooltip_controller(app)',
])
t = t.replace(old, new, 1)

helper_anchor = 'def screenshot_mode('
assert helper_anchor in t
helper = chr(10).join([
    'def _install_tooltip_controller(app) -> None:',
    '    """Own tooltips from the very first window, not from MainWindow.',
    '',
    '    Anything shown before the main window existed fell back to Qt\'s own',
    '    tooltip, which is the one that can come out dark.',
    '    """',
    '    if getattr(app, "_flat_tooltip_controller", None) is not None:',
    '        return',
    '    try:',
    '        from .ui.components import TooltipController',
    '',
    '        app._flat_tooltip_controller = TooltipController(app)',
    '    except Exception:',
    '        pass',
    '',
    '',
])
t = t.replace(helper_anchor, helper + helper_anchor, 1)
a.write_text(t, encoding='utf-8')
print('controller installed before any window')