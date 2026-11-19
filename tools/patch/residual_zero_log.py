from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'engine.py'
t = p.read_text(encoding='utf-8')
old = chr(10).join([
    '            self._log(',
    '                "INFO",',
    '                f"{device_id}: 表压零点取启动后 {len(window)} 次读数的平均 "',
    '                f"{mean:.3f} PSIA（{mean * 6.894757:.1f} kPa，极差 "',
    '                f"{spread:.3f} PSI），后续表压相对它计算。",',
    '            )',
])
new = chr(10).join([
    '            elapsed = now - started',
    '            self._log(',
    '                "INFO",',
    '                f"{device_id}: 表压零点取启动后 {elapsed:.1f} s 内 "',
    '                f"{len(window)} 次读数的平均 {mean:.3f} PSIA"',
    '                f"（{mean * 6.894757:.1f} kPa，极差 {spread:.3f} PSI），"',
    '                f"后续表压相对它计算。",',
    '            )',
])
assert old in t, 'zero log anchor'
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('zero log now carries elapsed seconds')