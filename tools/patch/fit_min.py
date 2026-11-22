
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'mac_chrome.py'
t = p.read_text(encoding='utf-8')
old = '''        height = max(height, content.sizeHint().height() + extra_h
                     + 2 * area.frameWidth())
        width = max(width, content.sizeHint().width() + extra_w
                    + 2 * area.frameWidth())'''
assert old in t
new = '''        needed = max(content.sizeHint().height(),
                     content.minimumSizeHint().height())
        height = max(height, needed + extra_h + 2 * area.frameWidth())
        width = max(width, content.sizeHint().width() + extra_w
                    + 2 * area.frameWidth())'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('content minimum taken into account')
