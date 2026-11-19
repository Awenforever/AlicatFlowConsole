from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'worker.py'
t = p.read_text(encoding='utf-8')
old = chr(10).join([
    '    def _engine_log(self, level: str, message: str) -> None:',
    '        self.log.emit(level, message)',
    '        self.session.event(level, message, self._current_condition)',
])
assert old in t, 'engine log anchor'
new = chr(10).join([
    '    def _engine_log(self, level: str, message: str) -> None:',
    '        # Only the signal: the window writes the line to events.csv when it',
    '        # appends it to the log panel.  Writing it here as well put every',
    '        # engine message in the file twice, nine milliseconds apart.',
    '        self.log.emit(level, message)',
])
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('engine log fanout reduced to one')