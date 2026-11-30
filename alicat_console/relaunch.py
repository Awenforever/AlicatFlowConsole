"""Restart the console as a fresh process."""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import QProcess, QTimer
from PySide6.QtWidgets import QApplication
import contextlib


def restart_application() -> None:
    app = QApplication.instance()
    lock = getattr(app, "_alicat_lock", None)
    if lock is not None:
        with contextlib.suppress(Exception):
            lock.unlock()
    QProcess.startDetached(sys.executable, list(sys.argv[1:]), os.getcwd())
    QTimer.singleShot(150, app.quit)
