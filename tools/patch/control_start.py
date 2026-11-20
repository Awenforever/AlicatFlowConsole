
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\app.py')
t = p.read_text(encoding='utf-8')
old = '''    window.showMaximized()'''
assert old in t, 'max anchor'
new = '''    window.showMaximized()
    if args.control_port:
        # Loopback only, and refuses to start in read-only mode: the whole
        # point is to drive the very link the window is already using.
        from .control_port import ControlServer

        window._control_server = ControlServer(window, int(args.control_port))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('control server starts with the window')
