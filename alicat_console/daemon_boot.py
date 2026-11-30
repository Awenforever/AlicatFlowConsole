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


def _daemon_command(port: int) -> list[str]:
    """Start the daemon so its RPC port equals the configured port.

    The daemon always binds RPC on main_port + 1; the window config names the
    RPC port, so the main port is one lower.
    """
    base = ([sys.executable, "--daemon"] if getattr(sys, "frozen", False)
            else [sys.executable, "-m", "alicat_console", "--daemon"])
    return base + ["--daemon-port", str(max(1, int(port) - 1))]


def ensure_daemon(cfg, log=None, wait_s: float = 6.0) -> bool:
    """Return True when a daemon is answering; start one if needed."""
    host = str(getattr(cfg, "io_daemon_host", "127.0.0.1") or "127.0.0.1")
    port = int(getattr(cfg, "io_daemon_port", 8767) or 8767)
    if daemon_reachable(host, port):
        return True
    try:
        flags = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        startupinfo = None
        if os.name == "nt":
            flags |= CREATE_NO_WINDOW
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE
        subprocess.Popen(
            _daemon_command(port),
            cwd=os.path.dirname(sys.executable) if getattr(sys, "frozen", False)
            else os.getcwd(),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, creationflags=flags, close_fds=True,
            startupinfo=startupinfo,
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


def _rpc(host: str, port: int, command: dict, timeout: float = 2.0) -> dict:
    import json
    with socket.create_connection((host, int(port)), timeout=timeout) as sock:
        sock.sendall((json.dumps(command) + chr(10)).encode("utf-8"))
        sock.settimeout(timeout)
        data = b""
        while not data.endswith(b"\n"):
            chunk = sock.recv(4096)
            if not chunk:
                break
            data += chunk
    try:
        return json.loads(data.decode("utf-8").strip() or "{}")
    except ValueError:
        return {}


def _rpc(host: str, port: int, request: dict, timeout: float = 3.0) -> dict:
    """One length-prefixed pickle RPC, matching DaemonEngine."""
    import pickle
    import struct
    payload = pickle.dumps(request, protocol=4)
    with socket.create_connection((host, int(port)), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(struct.pack(">I", len(payload)) + payload)
        header = b""
        while len(header) < 4:
            part = sock.recv(4 - len(header))
            if not part:
                return {}
            header += part
        size = struct.unpack(">I", header)[0]
        body = b""
        while len(body) < size:
            part = sock.recv(size - len(body))
            if not part:
                return {}
            body += part
    import pickle as _p
    try:
        return _p.loads(body)
    except Exception:
        return {}


def stop_daemon(cfg, log=None, wait_s: float = 6.0) -> bool:
    """Safely stop a running daemon: zero/hold devices, then exit it.

    Called only on a normal window exit.  A crash path never reaches this, so
    the daemon keeps running and applies the crash policy by itself.
    """
    host = str(getattr(cfg, "io_daemon_host", "127.0.0.1") or "127.0.0.1")
    port = int(getattr(cfg, "io_daemon_port", 8767) or 8767)
    if not daemon_reachable(host, port):
        return True
    try:
        _rpc(host, port, {"method": "shutdown", "args": [], "kwargs": {}})
    except OSError as exc:
        if log:
            log(f"关闭守护进程失败：{exc}")
        return False
    deadline = time.monotonic() + max(1.0, float(wait_s))
    while time.monotonic() < deadline:
        if not daemon_reachable(host, port):
            if log:
                log("守护进程已安全归零并退出。")
            return True
        time.sleep(0.1)
    if log:
        log("守护进程未在限定时间内退出。")
    return False
