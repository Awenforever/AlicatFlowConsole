from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '        scale = max(0.80, min(1.60, float(scale)))'
assert old in t
new = '''        scale = max(0.80, min(1.60, float(scale)))
        # Integer font pixels and hinting make the content grow about 2%
        # slower than the tile, which shows up as extra white space.  Nudge
        # the content up above the design size so the ink keeps pace.
        if scale > 1.05:
            scale = min(1.60, scale * 1.02)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('content compensation added')