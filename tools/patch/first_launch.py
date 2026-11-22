
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        self.resize(self.minimumSize())
        if getattr(self.cfg, "ui_view_mode", "list") != "grid":
            self._set_view_mode("grid", persist=False)'''
assert old in t
new = '''        self.resize(self.minimumSize())
        # First launch defaults to the grid, but a saved *manual* choice must
        # win: the operator explicitly picked the list and it has to come back.
        if (getattr(self.cfg, "ui_view_mode", "list") != "grid"
                and not getattr(self.cfg, "ui_view_mode_manual", False)):
            self._set_view_mode("grid", persist=False)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('manual view survives first launch')
