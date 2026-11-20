
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\app.py')
t = p.read_text(encoding='utf-8')
old = '''    if args.control_port:
        # Loopback only, and the writes go through this very window's link.
        from .control_port import ControlServer

        window._control_server = ControlServer(window, int(args.control_port))'''
assert old in t, 'ctl block'
new = '''    if args.control_port:
        # Loopback only, and the writes go through this very window's link.
        # A failure here must never take the window down with it.
        try:
            from .control_port import ControlServer

            window._control_server = ControlServer(
                window, int(args.control_port))
            logger.info("控制口已监听 127.0.0.1:%s", args.control_port)
        except Exception as exc:  # noqa: BLE001 - report, do not die
            logger.error("控制口启动失败：%s", exc)
            window._append_log("ERROR", f"控制口启动失败：{exc}")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('control port failure is now logged, not fatal')
