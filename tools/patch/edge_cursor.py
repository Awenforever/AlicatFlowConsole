
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

old = '''            pos = obj.mapTo(self, event.position().toPoint())
            edges = edge_at(pos.x(), pos.y(), self.width(), self.height())
            if edges is None:
                return False'''
assert old in t, 'edge none block'
new = '''            pos = obj.mapTo(self, event.position().toPoint())
            edges = edge_at(pos.x(), pos.y(), self.width(), self.height())
            if edges is None:
                # Leaving the rim must restore the normal arrow; the filter
                # used to set a resize cursor and never take it back, so the
                # whole window kept showing the two-headed arrow.
                if getattr(self, "_edge_cursor_on", False):
                    self._edge_cursor_on = False
                    self.unsetCursor()
                return False'''
t = t.replace(old, new, 1)

old2 = '''            self.setCursor(self._edge_cursor(edges))
            return False'''
assert old2 in t, 'edge cursor block'
new2 = '''            self._edge_cursor_on = True
            self.setCursor(self._edge_cursor(edges))
            return False'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('edge cursor resets when leaving the rim')
