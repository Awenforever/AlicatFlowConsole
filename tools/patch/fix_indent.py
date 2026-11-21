
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        if toolbar.layout() is not None:
            # Measured on the rig: the panel border sits at x=20, so the toolbar
        # margin plus its lead spacer must add up to the same column.
        toolbar.layout().setContentsMargins(4, 4, 10, 4)'''
assert old in t, 'broken block'
new = '''        if toolbar.layout() is not None:
            # Measured on the rig: the panel border sits at x=20, so the
            # margin plus the lead spacer below add up to the same column.
            toolbar.layout().setContentsMargins(4, 4, 10, 4)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('indentation repaired')
