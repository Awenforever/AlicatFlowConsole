
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new, count=1):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, count)


# import
sub('''from .icons import alicat_mark_icon, alicat_mark_pixmap, icon, role_icon''',
    '''from .card_metrics import CardMetrics
from .icons import alicat_mark_icon, alicat_mark_pixmap, icon, role_icon''')

# replace the body of set_ui_scale with the token applier
start = t.index('    def set_ui_scale(self, scale: float) -> None:')
end = t.index('    def set_drag_active(self, active: bool) -> None:')
new_body = '''    def set_ui_scale(self, scale: float) -> None:
        """Grow the whole card interior with the card.

        Every fixed size lives in CardMetrics; this is the one entry point
        that applies them, so a larger tile cannot leave half its contents at
        the 300 px design size.
        """
        self._apply_metrics(float(scale))

'''
t = t[:start] + new_body + t[end:]

# grid board: the scale must track the cell, not stop at 1.18
sub('''        scale = max(0.90, min(1.18, cell / self.DESIGN_W))''',
    '''        scale = max(0.85, min(2.0, cell / self.DESIGN_W))''')

# gauge may zoom as far as the card does
sub('''    def set_scale(self, scale: float) -> None:
        scale = max(0.8, min(1.6, float(scale)))''',
    '''    def set_scale(self, scale: float) -> None:
        scale = max(0.8, min(2.0, float(scale)))''')
p.write_text(t, encoding='utf-8')
print('scale wired: board -> card -> tokens')
