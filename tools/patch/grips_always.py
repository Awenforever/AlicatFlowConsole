
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''            if self.isMaximized() or self.isFullScreen():
                for grip in self._grips:
                    grip.hide()
                return
            for grip, (rect, _edges) in zip('''
assert old in t, 'grip hide anchor'
new = '''            # Keep the strips even when maximised: the window can be restored
            # by the system (Win+Down) without Qt noticing, and hidden strips
            # would then never come back.
            for grip, (rect, _edges) in zip('''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('grips stay visible')
