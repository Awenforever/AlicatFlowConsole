
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        if getattr(self.cfg, "ui_view_mode_manual", False):
            # The operator chose this view; width alone must not undo it.
            return
        if (self.cfg.ui_view_mode == "grid"
                and self._grid_cannot_fit_two_rows()):
            self._set_view_mode("list", adjust_width=False)
            return'''
assert old in t
new = '''        # Falling back to the list when the height cannot hold two rows is not
        # a preference: it applies even to a manually chosen grid.
        if (self.cfg.ui_view_mode == "grid"
                and self._grid_cannot_fit_two_rows()):
            self._set_view_mode("list", adjust_width=False)
            return
        if getattr(self.cfg, "ui_view_mode_manual", False):
            # The operator chose this view; width alone must not undo it.
            return'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('height fallback applied before the manual preference')
