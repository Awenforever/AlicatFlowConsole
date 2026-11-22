
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        self.mini.setGeometry(rect.x(), top, width, mini_h)
        painted = self._mini_painted_bottom()
        text_top = top + painted + 1'''
assert old in t
new = '''        self.mini.setGeometry(rect.x(), top, width, mini_h)
        # 240-degree dial: centre at 0.58h and both ends (where the needle
        # points at 0 %) are 0.23*min(w,h) below it.  Verified against the
        # rendered pixels: 40 px on a 49 px widget.
        painted = int(round(0.58 * mini_h + 0.23 * min(width, mini_h)))
        text_top = top + painted + 1'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('label placed by measured formula')
