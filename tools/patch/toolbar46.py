from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        # Pinned after addToolBar: adding it to a QMainWindow re-negotiates
        # the size constraints and cleared the fixed height.
        toolbar.setFixedHeight(36)'''
assert old in t, 'toolbar height anchor'
new = '''        # Pinned after addToolBar: adding it to a QMainWindow re-negotiates
        # the size constraints and cleared the fixed height.  46 px instead of
        # 36: the operator asked for a taller menu bar on 2026-11-19.
        toolbar.setFixedHeight(46)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('toolbar height 36 -> 46')