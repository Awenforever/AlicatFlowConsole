
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

# no window-wide cursor at all: the grips own the edge cursors
old_reset = '''            if edges is None:
                # Leaving the rim must restore the normal arrow; the filter
                # used to set a resize cursor and never take it back, so the
                # whole window kept showing the two-headed arrow.
                if getattr(self, "_edge_cursor_on", False):
                    self._edge_cursor_on = False
                    self.unsetCursor()
                return False'''
assert old_reset in t, 'reset block'
t = t.replace(old_reset, '''            if edges is None:
                return False''', 1)

old_leave = '''            if kind == QEvent.Leave:
                if getattr(self, "_edge_cursor_on", False):
                    self._edge_cursor_on = False
                    self.unsetCursor()
                return False
'''
assert old_leave in t, 'leave block'
t = t.replace(old_leave, '', 1)

old_cursor = '''            self._edge_cursor_on = True
            self.setCursor(self._edge_cursor(edges))
            return False'''
assert old_cursor in t, 'cursor block'
t = t.replace(old_cursor, '''            # Cursor shape belongs to the grip widgets on the rim; setting it
            # on the window leaked a resize cursor across the whole client
            # area.  Only the press is handled here.
            return False''', 1)
p.write_text(t, encoding='utf-8')
print('window-wide resize cursor removed')
