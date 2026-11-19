from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''            "QToolButton#gasButton:hover { color:#316CF4; }"))
            "QToolButton#gasButton:hover { color:#316CF4; }"
            "QToolButton#gasButton::menu-indicator { width:9px; }"
        )'''
assert old in t, 'gas block anchor'
new = '''            "QToolButton#gasButton:hover { color:#316CF4; }"
            "QToolButton#gasButton::menu-indicator { width:9px; }"))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('gas block repaired')