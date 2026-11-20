
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

# 1. rename my duplicate into a helper that returns "consumed"
start = t.index('    def eventFilter(self, obj, event):  # noqa: N802 - Qt API')
end = t.index('    def _request_resize(self, edges) -> bool:')
block = t[start:end]
assert 'isinstance(obj, QWidget)' in block, 'edge filter block'
new_block = block.replace('    def eventFilter(self, obj, event):  # noqa: N802 - Qt API',
                          '    def _edge_filter(self, obj, event) -> bool:')
new_block = new_block.replace('return super().eventFilter(obj, event)',
                              'return False')
t = t[:start] + new_block + t[end:]

# 2. hook it into the real (last) eventFilter
old = '''    def eventFilter(self, obj, event) -> bool:
        if (event.type() == QEvent.Type.Resize'''
assert old in t, 'real filter anchor'
new = '''    def eventFilter(self, obj, event) -> bool:
        if self._edge_filter(obj, event):
            return True
        if (event.type() == QEvent.Type.Resize'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('edge filter merged into the real handler')
