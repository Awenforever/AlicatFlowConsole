
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# 1. the grid is two columns, always: that was a hard boundary.
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
start = t.index('    def _columns(self) -> int:')
end = t.index('    def resizeEvent(self, event) -> None:', start)
new = '''    def _columns(self) -> int:
        # Two columns is the operator's hard boundary for this board: more
        # devices stack downwards, never sideways.
        return self.GRID_COLS if self.mode == "grid" else 1

'''
t = t[:start] + new + t[end:]

# 2. the interior must track the card, not stop at 1.6: with a fixed two
#    column grid a wide panel means wide tiles, and a half-scaled interior is
#    exactly the "empty card" the operator rejected.
t = t.replace('        scale = max(0.85, min(1.6, cell / self.DESIGN_W))',
              '        scale = max(0.85, min(2.6, cell / self.DESIGN_W))', 1)
p.write_text(t, encoding='utf-8')

# 3. the metric table and the gauge have to allow the same range.
p = ROOT / 'alicat_console' / 'ui' / 'card_metrics.py'
t = p.read_text(encoding='utf-8')
t = t.replace('        s = max(0.85, min(2.0, float(s)))',
              '        s = max(0.85, min(2.6, float(s)))', 1)
p.write_text(t, encoding='utf-8')

p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
t = t.replace('        scale = max(0.8, min(2.0, float(scale)))',
              '        scale = max(0.8, min(2.6, float(scale)))', 1)
t = t.replace('        scale = max(0.85, min(2.0, float(scale)))',
              '        scale = max(0.85, min(2.6, float(scale)))', 1)
p.write_text(t, encoding='utf-8')
print('two columns restored; interior scale follows the tile')
