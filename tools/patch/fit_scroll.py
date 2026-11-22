
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'mac_chrome.py'
t = p.read_text(encoding='utf-8')
old = '''    hint = dialog.sizeHint()
    width = max(hint.width(), dialog.width())
    height = max(hint.height(), dialog.height())'''
assert old in t
new = '''    hint = dialog.sizeHint()
    width = max(hint.width(), dialog.width())
    height = max(hint.height(), dialog.height())
    # Content inside a QScrollArea is not part of the dialog's sizeHint, so a
    # tall form still opened clipped with a scrollbar.  Ask the scroll content
    # how much room it needs and add the non-scrolling chrome around it.
    from PySide6.QtWidgets import QScrollArea

    for area in dialog.findChildren(QScrollArea):
        content = area.widget()
        if content is None:
            continue
        extra_h = dialog.height() - area.height() if area.height() else 0
        extra_w = dialog.width() - area.width() if area.width() else 0
        height = max(height, content.sizeHint().height() + extra_h
                     + 2 * area.frameWidth())
        width = max(width, content.sizeHint().width() + extra_w
                    + 2 * area.frameWidth())'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('scroll content taken into account')
