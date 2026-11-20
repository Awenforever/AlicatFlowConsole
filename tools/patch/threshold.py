
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''    LIST_AUTO_WIDTH = int(CardBoard.switch_width())
    GRID_AUTO_WIDTH = LIST_AUTO_WIDTH - 20'''
assert old in t, 'threshold anchor'
new = '''    # Grid cannot grow past two maximum tiles, so that width hands over to the
    # list.  The list hands back to the grid at the width the frozen baseline
    # used (610): below it a list row starts dropping fields.
    LIST_AUTO_WIDTH = int(CardBoard.switch_width())
    GRID_AUTO_WIDTH = 610'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('list<-grid threshold restored to the baseline 610')
