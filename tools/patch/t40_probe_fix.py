from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'tools' / 'probe_t40.py'
t = p.read_text(encoding='utf-8')
t = t.replace('    ys = range(int(h * 0.20), int(h * 0.72))', '    ys = range(int(h * 0.42), int(h * 0.86))', 1)
t = t.replace('            if c.alpha() > 40 and (c.red() + c.green() + c.blue()) < background - 90:',
              '            if c.alpha() > 40 and (c.red() + c.green() + c.blue()) < background - 40:', 1)
p.write_text(t, encoding='utf-8')
print('probe band widened')