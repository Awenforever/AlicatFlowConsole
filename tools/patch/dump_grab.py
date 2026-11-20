
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''            (_data_dir() / "layout_dump.txt").write_text(
                str(info), encoding="utf-8")'''
assert old in t, 'grab anchor'
new = '''            (_data_dir() / "layout_dump.txt").write_text(
                str(info), encoding="utf-8")
            self.grab().save(str(_data_dir() / "layout_grab.png"), "PNG")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('dump also grabs the window')
