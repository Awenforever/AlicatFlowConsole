
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        import os as _os

        if _os.environ.get("ALICAT_UI_DEBUG_LAYOUT") != "1":
            return'''
assert old in t, 'flag anchor'
new = '''        import os as _os

        from ..config import app_data_dir

        flag = app_data_dir() / "layout_debug.flag"
        if _os.environ.get("ALICAT_UI_DEBUG_LAYOUT") != "1" and not flag.exists():
            return'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('layout dump can be armed with a flag file')
