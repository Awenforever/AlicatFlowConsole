from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
t = a.read_text(encoding='utf-8')
old = '            frame = owner.grab()'
assert old in t, 'grab anchor'
new = chr(10).join([
    '            # A native tooltip is a separate window: only a screen grab',
    '            # can prove whether one appeared.',
    '            screen = app.primaryScreen()',
    '            shot = screen.grabWindow(0) if screen is not None else None',
    '            if shot is not None and not shot.isNull():',
    '                shot.save(str(target_dir / f"{index:02d}-{win_name}-screen.png"),',
    '                          "PNG")',
    '            frame = owner.grab()',
])
t = t.replace(old, new, 1)
a.write_text(t, encoding='utf-8')
print('screen grab added')