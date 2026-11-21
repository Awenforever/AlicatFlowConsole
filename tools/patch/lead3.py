
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        # 13 px + the 10 px margin puts the first button at x=16, exactly on
        # the left panel border (the central layout margin).
        lead.setFixedWidth(13)'''
assert old in t
new = '''        # The button frame starts at x=6 so its icon lands on x=18, the
        # visible left border of the panel below it (the frame carries its own
        # padding, which is why the widget edge is not the visual edge).
        lead.setFixedWidth(3)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('toolbar lead set for visual alignment')
