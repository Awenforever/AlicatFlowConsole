
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
start = t.index('''        if etype in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove,
                     QEvent.Type.MouseButtonRelease):''')
end = t.index('''        if (event.type() == QEvent.Type.Resize
                and getattr(self, "table", None) is not None
                and obj is self.table.viewport()):''')
new = '''        if etype in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove):
            # Card drag is owned by CardBoard's own filter; this window-wide
            # filter only serves the resize edges.
            if not isinstance(obj, DragHandle) and self._edge_filter(obj, event):
                return True
'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('window filter no longer swallows card-drag presses')
