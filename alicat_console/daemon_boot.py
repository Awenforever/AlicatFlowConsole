"""Bring the I/O daemon up before the window tries to use it.

The daemon is the part that keeps polling when the window dies; requiring the
operator to start it by hand made the default deployment quietly fall back to
a direct serial link.  This module probes the loopback port, starts a detached
daemon when it is missing, and reports whether the window may use it.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time

DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_NO_WINDOW = 0x08000000


def daemon_reachable(host: str, port: int, timeout: float = 0.25) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def _daemon_command() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--daemon"]
    return [sys.executable, "-m", "alicat_console", "--daemon"]


def ensure_daemon(cfg, log=None, wait_s: float = 6.0) -> bool:
    """Return True when a daemon is answering; start one if needed."""
    host = str(getattr(cfg, "io_daemon_host", "127.0.0.1") or "127.0.0.1")
    port = int(getattr(cfg, "io_daemon_port", 8767) or 8767)
    if daemon_reachable(host, port):
        return True
    try:
        flags = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        if os.name == "nt":
            flags |= CREATE_NO_WINDOW
        subprocess.Popen(
            _daemon_command(),
            cwd=os.path.dirname(sys.executable) if getattr(sys, "frozen", False)
            else os.getcwd(),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, creationflags=flags, close_fds=True,
        )
        if log:
            log(f"守护进程未运行，已在后台启动 alicatd（端口 {port}）。")
    except Exception as exc:
        if log:
            log(f"守护进程启动失败：{exc}；本次回退为窗口直连串口。")
        return False
    deadline = time.monotonic() + max(1.0, float(wait_s))
    while time.monotonic() < deadline:
        if daemon_reachable(host, port, timeout=0.3):
            return True
        time.sleep(0.15)
    if log:
        log("守护进程在限定时间内没有应答；本次回退为窗口直连串口。")
    return False
