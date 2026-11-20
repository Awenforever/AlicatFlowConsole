
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''        scale = max(0.80, min(1.70, float(scale)))
        if scale > 1.05:
            scale = min(1.72, scale * 1.06)'''
assert old in t, 'compensation anchor'
new = '''        scale = max(0.80, min(1.72, float(scale)))
        if scale > 1.05:
            # Integer font pixels and hinting make the content grow about 2%
            # slower than the tile.  The nudge grows with the tile so the blank
            # share never rises above the minimum tile's.
            extra = 1.06 + 0.09 * max(0.0, (scale - 1.30)) / 0.23
            scale = min(1.78, scale * extra)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('compensation ramps with the tile')
