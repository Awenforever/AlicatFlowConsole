
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\app.py')
t = p.read_text(encoding='utf-8')

# remove the misplaced block (it landed in the screenshot helper)
wrong = '''    window.showMaximized()
    if args.control_port:
        # Loopback only, and refuses to start in read-only mode: the whole
        # point is to drive the very link the window is already using.
        from .control_port import ControlServer

        window._control_server = ControlServer(window, int(args.control_port))
    target_dir = Path(out_dir)'''
assert wrong in t, 'wrong block'
t = t.replace(wrong, '''    window.showMaximized()
    target_dir = Path(out_dir)''', 1)

# and put it in the real startup path
right = '''    window.showMaximized()
    if args.ui_smoke:
        return _run_ui_smoke(app, window, args.ui_smoke_output)'''
assert right in t, 'real path'
t = t.replace(right, '''    window.showMaximized()
    if args.control_port:
        # Loopback only, and the writes go through this very window's link.
        from .control_port import ControlServer

        window._control_server = ControlServer(window, int(args.control_port))
    if args.ui_smoke:
        return _run_ui_smoke(app, window, args.ui_smoke_output)''', 1)
p.write_text(t, encoding='utf-8')
print('control server moved to the real startup path')
