
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')
anchor = 'def _install_heartbeat(app) -> None:'
assert anchor in t
if '_flash_probe(window, folder)' in t:
    print('already present')
else:
    body = '''def _flash_probe(window, folder) -> None:
    """Diagnostic: capture the desktop right after 扫描设备 is triggered.

    Enabled only by ALICAT_FLASH_DIR.  The click and the frames must happen in
    the same Windows session as the window, which is why this lives in the
    app rather than in a shell probe.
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
        screen.grabWindow(0).save(str(out / f"shot-{delay_ms:04d}ms.png"), "PNG")
        tops = sorted(type(w).__name__ for w in QGuiApplication.topLevelWidgets()
                      if w.isVisible())
        note(f"{delay_ms}ms elapsed={(_time.monotonic() - start['t']) * 1000:.0f}ms "
             f"tops={tops}")

    def begin() -> None:
        start["t"] = _time.monotonic()
        window.action_scan.trigger()
        for delay in delays:
            QTimer.singleShot(delay, lambda d=delay: shoot(d))
        def finish() -> None:
            window._force_close = True
            window.close()
        QTimer.singleShot(2600, finish)
        QTimer.singleShot(3400, lambda: QApplication.instance().quit())

    QTimer.singleShot(1800, begin)


'''
    t = t.replace(anchor, body + anchor, 1)
    p.write_text(t, encoding='utf-8')
    print('function inserted')
