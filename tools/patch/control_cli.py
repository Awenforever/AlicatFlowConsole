
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\app.py')
t = p.read_text(encoding='utf-8')

old = '''    parser.add_argument("--config", help="config JSON path")'''
assert old in t, 'arg anchor'
new = '''    parser.add_argument("--control-port", type=int, default=0,
                        help="loopback command port (127.0.0.1 only); writes go "
                             "through the app's own serial link")
    parser.add_argument("--config", help="config JSON path")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('cli flag added')
