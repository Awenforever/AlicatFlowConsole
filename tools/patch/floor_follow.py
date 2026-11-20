
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''        if changed:
            self.cfg.ui_view_mode = mode
            if persist:
                self._persist_config()'''
assert old in t, 'view mode anchor'
new = '''        if changed:
            self.cfg.ui_view_mode = mode
            self._apply_panel_floor()
            if persist:
                self._persist_config()'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('floor follows the view mode')
