"""Hold running QThreads until they finish, and join them before exit.

Qt aborts the whole process with "QThread: Destroyed while thread is still
running" when a QThread object dies while its thread runs.  Dialogs hand
their workers here when they close mid-work; the app then waits for whatever
is still running during aboutToQuit, so exit stays clean instead of fatal.
"""
from __future__ import annotations

import contextlib
import time

_PENDING: list = []
_HOOKED = False


def _hook_quit() -> None:
    """Join pending threads when the application quits (once).

    Both hooks are needed: a normal run quits through aboutToQuit, while a
    headless script or a test exits without ever entering the event loop, and
    there the interpreter would otherwise tear Qt down with a thread alive."""
    global _HOOKED
    if _HOOKED:
        return
    _HOOKED = True
    import atexit

    atexit.register(join_all)
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is not None:
        app.aboutToQuit.connect(join_all)


def keep_alive(thread, join_ms: int = 20000) -> None:
    """Let the thread outlive whatever created it; join it at quit."""
    if thread is None:
        return
    _hook_quit()
    if thread not in _PENDING:
        _PENDING.append(thread)
        thread.finished.connect(lambda t=thread: _forget(t))
    thread.join_ms = join_ms
    # Detach from the creating widget: its destruction must not kill the
    # thread object.
    with contextlib.suppress(RuntimeError):
        thread.setParent(None)


def _forget(thread) -> None:
    with contextlib.suppress(ValueError):
        _PENDING.remove(thread)


def pending() -> int:
    return len(_PENDING)


def join_all(default_join_ms: int = 20000) -> None:
    """Wait for every kept thread; bounded so quitting cannot hang forever."""
    for thread in list(_PENDING):
        if not thread.isRunning():
            _forget(thread)
            continue
        budget = int(getattr(thread, 'join_ms', default_join_ms) or default_join_ms)
        deadline = time.monotonic() + budget / 1000.0
        while thread.isRunning() and time.monotonic() < deadline:
            thread.wait(50)
        _forget(thread)