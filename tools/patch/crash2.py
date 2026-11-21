
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


def write(path, text):
    (ROOT / path).write_text(text, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, f"{path}: {old[:60]!r}"
    write(path, t.replace(old, new, 1))


# crash + heartbeat helpers live next to the launcher
sub('alicat_console/app.py',
    'def main(argv: list[str] | None = None) -> int:',
    '''CRASH_LOG_NAME = "crash.log"
HEARTBEAT_NAME = "heartbeat"
HEARTBEAT_MS = 200


def _install_crash_handlers() -> None:
    """Leave a file behind when the process dies.

    A windowed build has no console, so a native crash used to vanish without
    a trace.  faulthandler writes the Python stack for hard faults; the
    excepthook covers ordinary uncaught exceptions.
    """
    from .config import app_data_dir

    try:
        path = app_data_dir() / CRASH_LOG_NAME
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(path, "a", encoding="utf-8", buffering=1)
        faulthandler.enable(file=handle, all_threads=True)
        import atexit

        atexit.register(handle.close)
    except Exception:
        pass

    def _hook(exc_type, exc, tb):
        import traceback

        try:
            with open(app_data_dir() / CRASH_LOG_NAME, "a",
                      encoding="utf-8") as fh:
                fh.write("\\n--- uncaught exception ---\\n")
                traceback.print_exception(exc_type, exc, tb, file=fh)
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _hook


def _install_heartbeat(app) -> None:
    """Touch a file while the UI thread is alive.

    The supervisor watches this file; a frozen UI stops touching it even
    though the process still exists, which is exactly the case a plain
    process check cannot see.
    """
    from PySide6.QtCore import QTimer

    from .config import app_data_dir

    try:
        path = app_data_dir() / HEARTBEAT_NAME
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(int(__import__("time").time())), encoding="utf-8")
    except Exception:
        return

    def _beat() -> None:
        try:
            path.write_text(str(int(__import__("time").time())),
                            encoding="utf-8")
        except Exception:
            pass

    timer = QTimer(app)
    timer.setInterval(HEARTBEAT_MS)
    timer.timeout.connect(_beat)
    timer.start()
    app._heartbeat_timer = timer


def main(argv: list[str] | None = None) -> int:''')

# start the heartbeat right after the window exists
sub('alicat_console/app.py',
    '''    window._instance_lock = lock''',
    '''    window._instance_lock = lock
    _install_heartbeat(app)''')
print('crash handlers and heartbeat installed')
