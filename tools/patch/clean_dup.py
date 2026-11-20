
from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        self.status_badge.setVisible(show_badge or badge_tone == "ok" and False)
        self.status_badge.setVisible(show_badge)'''
assert old in t
t = t.replace(old, '''        self.status_badge.setVisible(show_badge)''', 1)
p.write_text(t, encoding='utf-8')
print('cleaned')
