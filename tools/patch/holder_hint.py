
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\engine.py')
t = p.read_text(encoding='utf-8')
old = '''            warnings.append(f"串口 {port_id}: {err}") + holder_hint'''
assert old in t, 'hint anchor'
new = '''            # The hint belongs inside the appended string: the old form added
            # it to append()'s return value, so a failing port raised
            # TypeError instead of reporting which port failed.
            warnings.append(f"串口 {port_id}: {err}{holder_hint}")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('port-failure reporting fixed')
