from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
s = root / 'alicat_console' / 'session.py'
t = s.read_text(encoding='utf-8')
old = chr(10).join([
    '        try:',
    '            handle.close()',
    '            path.replace(path.with_name(f"{path.stem}.{generation}{path.suffix}"))',
    '        except Exception:',
    '            pass',
])
assert old in t, 'rotate anchor'
new = chr(10).join([
    '        self.KEEP_GENERATIONS = 3',
    '        try:',
    '            handle.close()',
    '            path.replace(path.with_name(f"{path.stem}.{generation}{path.suffix}"))',
    '            stale = generation - self.KEEP_GENERATIONS',
    '            if stale > 0:',
    '                old_file = path.with_name(f"{path.stem}.{stale}{path.suffix}")',
    '                if old_file.exists():',
    '                    old_file.unlink()',
    '        except Exception:',
    '            pass',
])
t = t.replace(old, new, 1)
s.write_text(t, encoding='utf-8')
print('generations capped at three')