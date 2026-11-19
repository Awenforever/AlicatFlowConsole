from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'engine.py'
t = p.read_text(encoding='utf-8')
lines = t.split(chr(10))
for i, line in enumerate(lines):
    if 'warnings.append(f"串口 {port_id}: {err}")' in line:
        lines[i] = line.rstrip() + ' + holder_hint'
        break
else:
    raise SystemExit('append point missing')
p.write_text(chr(10).join(lines), encoding='utf-8')
print('holder hint appended to the warning line')