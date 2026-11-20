
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''    def _columns(self) -> int:
        return self.GRID_COLS if self.mode == "grid" else 1''',
    '''    def _columns(self) -> int:
        """Two columns at the design width, more when the panel earns them.

        Letting a single tile grow without limit is what made a wide panel look
        empty even after the interior learned to scale: past ~460 px the card
        should be joined by another column instead of stretching further.
        """
        if self.mode != "grid":
            return 1
        width = max(1, self.width())
        ideal = int(round(width / 360.0))
        return max(1, min(4, ideal))''')

sub('''        scale = max(0.85, min(2.0, cell / self.DESIGN_W))''',
    '''        scale = max(0.85, min(1.6, cell / self.DESIGN_W))''')
p.write_text(t, encoding='utf-8')
print('grid reflows into columns instead of endless stretching')
