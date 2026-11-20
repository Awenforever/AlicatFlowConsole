
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\control_port.py')
t = p.read_text(encoding='utf-8')
old = '''HARD_CAP_FRACTION = 0.05      # of full scale, per single command'''
assert old in t, 'cap anchor'
new = '''# Per single command, as a fraction of full scale.  Small steps are what this
# rig tolerates while the flow path is still being characterised; the value is
# deliberately not a config file setting so nothing can widen it silently.
HARD_CAP_FRACTION = 0.10'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('control step cap is 10 percent')
