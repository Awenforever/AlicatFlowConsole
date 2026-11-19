from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'worker.py'
t = p.read_text(encoding='utf-8')
old = '    def _do_connect(self) -> None:'
assert old in t
new = chr(10).join([
    '    def _do_connect(self) -> None:',
    '        # The supervisor retry branch and a queued "connect" can both fire',
    '        # during start-up; a second connect re-opened every port and reset',
    '        # the zero window, which is why each zero line appeared twice.',
    '        if self.engine is not None and getattr(self.engine, "connected", False):',
    '            return',
])
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('double connect guarded')