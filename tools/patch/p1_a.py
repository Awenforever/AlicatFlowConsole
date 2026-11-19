from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')

# --- #10 remove the geometry debug line ---
m = root / 'alicat_console' / 'ui' / 'main_window.py'
t = m.read_text(encoding='utf-8')
start = t.index('    def _log_geometry_once(self) -> None:')
end = t.index('    def showEvent(self, event) -> None:  # noqa: N802 - Qt API', start)
t = t[:start] + t[end:]
t = t.replace('        QTimer.singleShot(400, self._log_geometry_once)' + chr(10), '')
m.write_text(t, encoding='utf-8')

# --- #2 no DEBUG row per poll ---
w = root / 'alicat_console' / 'worker.py'
wt = w.read_text(encoding='utf-8')
old = '        self.session.event("DEBUG", "轮询")'
assert old in wt, 'poll event anchor'
new = ('        # No event row per poll: it wrote 4.4 rows a second into the' + chr(10) +
       '        # file operators are asked to send us, burying the real events.' + chr(10) +
       '        self._poll_count = getattr(self, "_poll_count", 0) + 1')
wt = wt.replace(old, new, 1)
w.write_text(wt, encoding='utf-8')

# --- #9 app.log with a BOM so other tools read it as UTF-8 ---
a = root / 'alicat_console' / 'logging_setup.py'
if not a.exists():
    a = root / 'alicat_console' / 'config.py'
at = a.read_text(encoding='utf-8')
if 'FileHandler' in at:
    at = at.replace('encoding="utf-8"', 'encoding="utf-8-sig"')
    a.write_text(at, encoding='utf-8')
    print('log handler encoding set to utf-8-sig in', a.name)
else:
    print('log handler not in', a.name)
print('items 10, 2, 9 touched')