
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\bus.py')
t = p.read_text(encoding='utf-8')
old = '''    build_hold_closed, build_poll, build_setpoint, build_setpoint_query,'''
assert old in t
new = '''    build_hold_closed, build_poll, build_setpoint, build_setpoint_counts,
    build_setpoint_query,'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('import fixed')
