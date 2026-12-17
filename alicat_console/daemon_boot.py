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


#: Cached liveness.  A refused loopback connection is not instant on Windows:
#: measured 2.03 s per attempt here, so probing from the UI thread froze the
#: window for two seconds every time the footer repainted while alicatd was
#: down.  The cache answers from the last probe and refreshes behind the UI.
_REACH: dict[tuple[str, int], tuple[float, bool]] = {}
_REACH_BUSY: set[tuple[str, int]] = set()


def daemon_reachable_cached(host: str, port: int, max_age: float = 2.0,
                            timeout: float = 0.25) -> bool:
    """Liveness for the UI thread: never blocks, refreshes in the background."""
    key = (str(host), int(port))
    now = time.monotonic()
    seen = _REACH.get(key)
    if seen is not None and now - seen[0] < max_age:
        return seen[1]
    if key not in _REACH_BUSY:
        _REACH_BUSY.add(key)

        def probe() -> None:
            try:
                _REACH[key] = (time.monotonic(),
                               daemon_reachable(host, port, timeout))
            finally:
                _REACH_BUSY.discard(key)

        import threading

        threading.Thread(target=probe, name="alicatd-probe", daemon=True).start()
    return bool(seen[1]) if seen is not None else False


def _daemon_command(port: int, config_path=None) -> list[str]:
    """Start the daemon so its RPC port equals the configured port.

    The daemon always binds RPC on main_port + 1; the window config names the
    RPC port, so the main port is one lower.  The config file travels with it:
    a daemon started without one serves the default app-data profile, so a
    window launched with --config would talk to a different set of buses.
    """
    base = ([sys.executable, "--daemon"] if getattr(sys, "frozen", False)
            else [sys.executable, "-m", "alicat_console", "--daemon"])
    command = base + ["--daemon-port", str(max(1, int(port) - 1))]
    if config_path:
        command.extend(["--config", str(config_path)])
    return command


def ensure_daemon(cfg, log=None, wait_s: float = 6.0,
                 config_path=None) -> bool:
    """Return True when a daemon is answering; start one if needed."""
    host = str(getattr(cfg, "io_daemon_host", "127.0.0.1") or "127.0.0.1")
    port = int(getattr(cfg, "io_daemon_port", 8767) or 8767)
    if config_path is None:
        from .config import active_config_path

        config_path = active_config_path()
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
            _daemon_command(port, config_path),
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

    Called on a normal window exit and before a config-change restart
    (restart_daemon).  A crash path never reaches this, so the daemon keeps
    running and applies the crash policy by itself.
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


def config_fingerprint(cfg) -> str:
    """Stable digest of the ports and devices a daemon serves for a profile."""
    import dataclasses
    import hashlib
    import json

    payload = {
        "ports": [dataclasses.asdict(p) for p in getattr(cfg, "ports", []) or []],
        "devices": [dataclasses.asdict(d)
                    for d in getattr(cfg, "devices", []) or []],
    }
    blob = json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def restart_daemon(cfg, log=None, wait_s: float = 6.0,
                   config_path=None) -> bool:
    """Stop a daemon that holds an old profile, then start one for this config.

    The stop goes through the normal shutdown request, so the daemon performs
    its safe-stop policy before exiting.  Called after the device/port set was
    changed (scan apply, settings) and the window is about to reconnect.
    """
    host = str(getattr(cfg, "io_daemon_host", "127.0.0.1") or "127.0.0.1")
    port = int(getattr(cfg, "io_daemon_port", 8767) or 8767)
    if daemon_reachable(host, port):
        if not stop_daemon(cfg, log=log, wait_s=wait_s):
            if log:
                log("旧守护进程未能停止；本次回退为窗口直连串口。")
            return False
    return ensure_daemon(cfg, log=log, wait_s=wait_s, config_path=config_path)
