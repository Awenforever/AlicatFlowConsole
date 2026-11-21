
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


t = read('alicat_console/app.py')
old = '''def _install_heartbeat(app) -> None:'''
assert old in t
hook = '''def _flash_probe(window, folder) -> None:
    """Capture the real desktop right after 扫描设备 is triggered.

    Diagnostic only: enabled by ALICAT_FLASH_DIR when the operator asks for
    evidence of the one-frame window.  Lives here so the click and the frames
    happen in the same session as the window.
    """
    import time as _time
    from pathlib import Path as _Path

    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QGuiApplication

    out = _Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    log = out / "probe.log"

    def note(text: str) -> None:
        with log.open("a", encoding="utf-8") as fh:
            fh.write(text + chr(10))

    delays = [0, 1, 5, 10, 20, 30, 50, 75, 100, 150, 200, 300, 500, 750, 1000]
    screen = QGuiApplication.primaryScreen()
    start = {"t": 0.0}

    def shoot(delay_ms: int) -> None:
        pixmap = screen.grabWindow(0)
        pixmap.save(str(out / f"shot-{delay_ms}ms.png"), "PNG")
        tops = [(type(w).__name__, w.windowTitle())
                for w in QGuiApplication.topLevelWidgets() if w.isVisible()]
        note(f"{delay_ms}ms t={(_time.monotonic() - start['t']) * 1000:.0f}ms tops={tops}")

    def begin() -> None:
        start["t"] = _time.monotonic()
        window.action_scan.trigger()
        for delay in delays:
            QTimer.singleShot(delay, lambda d=delay: shoot(d))
        QTimer.singleShot(2600, lambda: window.close())

    QTimer.singleShot(1800, begin)


def _install_heartbeat(app) -> None:'''
t = t.replace(old, hook, 1)

old2 = '''    window = MainWindow(cfg, demo=args.demo, control_port=args.control_port)'''
assert old2 in t
t = t.replace(old2, old2 + '''
    flash_dir = os.environ.get("ALICAT_FLASH_DIR")
    if flash_dir:
        _flash_probe(window, flash_dir)''', 1)
write('alicat_console/app.py', t)
print('flash probe hook added')
