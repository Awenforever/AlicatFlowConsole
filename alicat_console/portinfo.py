"""What is actually on each configured serial port, and who is using it.

Tomorrow's rig carries an unstable unit: the first question after a failure is
always "is the port there, is something else holding it, or is the device
simply not answering".  This module answers that without touching a device.
"""
from __future__ import annotations

import os
import subprocess
from dataclasses import asdict, dataclass
import contextlib

# Programs that commonly hold a COM port on a rig like this one.
KNOWN_HOLDERS = (
    "FlowVision",
    "putty",
    "hypertrm",
    "realterm",
    "sscom",
    "comassistant",
    "AlicatFlowConsole",
    "viewer",
)


@dataclass
class PortFacts:
    port: str
    present: bool = False
    device: str = ""
    serial: str = ""
    vid_pid: str = ""
    expected_serial: str = ""
    serial_matches: bool | None = None
    open_ok: bool | None = None
    error_kind: str = ""
    error: str = ""

    def verdict(self) -> str:
        if not self.present:
            return "端口不存在（设备未连接或被拔掉）"
        if self.open_ok:
            return "端口可打开"
        if self.error_kind == "in-use":
            return "端口被占用"
        if self.error_kind == "denied":
            return "没有权限打开"
        return f"打不开：{self.error}"


def present_ports() -> dict[str, dict]:
    """Map COM name -> device facts, from pyserial's enumerator."""
    found: dict[str, dict] = {}
    try:
        from serial.tools import list_ports
    except Exception:
        return found
    for info in list_ports.comports():
        found[str(info.device)] = {
            "device": info.description or "",
            "serial": info.serial_number or "",
            "vid_pid": (f"{info.vid:04X}:{info.pid:04X}"
                        if info.vid is not None and info.pid is not None else ""),
        }
    return found


def running_apps() -> list[str]:
    """Names of running programs that could hold a port."""
    try:
        startupinfo = None
        if os.name == "nt":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE
        output = subprocess.run(
            ["tasklist", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            startupinfo=startupinfo,
        ).stdout
    except Exception:
        return []
    names: list[str] = []
    for line in output.splitlines():
        name = line.split(",")[0].strip().strip('"')
        if not name:
            continue
        lowered = name.lower()
        for holder in KNOWN_HOLDERS:
            if holder.lower() in lowered:
                names.append(name)
                break
    return sorted(set(names))


def probe(port: str, timeout_s: float = 0.4) -> tuple[bool, str, str]:
    """Try to open and immediately close the port.

    Nothing is written, so a working device is not disturbed; the answer says
    whether the port is free for this process.
    """
    try:
        import serial
    except Exception as exc:  # pragma: no cover - dependency problem
        return False, "other", f"pyserial 不可用：{exc}"
    try:
        handle = serial.Serial(port, timeout=timeout_s, write_timeout=timeout_s)
    except PermissionError as exc:
        return False, "in-use", str(exc)
    except FileNotFoundError as exc:
        return False, "absent", str(exc)
    except OSError as exc:
        text = str(exc)
        lowered = text.lower()
        if "access is denied" in lowered or "拒绝访问" in text:
            return False, "in-use", text
        if "cannot find" in lowered or "系统找不到" in text:
            return False, "absent", text
        return False, "other", text
    except Exception as exc:
        return False, "other", str(exc)
    with contextlib.suppress(Exception):
        handle.close()
    return True, "", ""


def report(port_cfgs) -> dict:
    found = present_ports()
    apps = running_apps()
    rows: list[PortFacts] = []
    for cfg in port_cfgs:
        name = str(getattr(cfg, "port", "") or "")
        expected = str(getattr(cfg, "serial", "") or "")
        facts = PortFacts(port=name, expected_serial=expected)
        info = found.get(name)
        if info:
            facts.present = True
            facts.device = info.get("device", "")
            facts.serial = info.get("serial", "")
            facts.vid_pid = info.get("vid_pid", "")
            if expected:
                facts.serial_matches = (facts.serial == expected
                                        if facts.serial else None)
        ok, kind, error = probe(name)
        facts.open_ok = ok
        facts.error_kind = kind
        facts.error = error
        rows.append(facts)
    return {
        "ports": [asdict(row) | {"verdict": row.verdict()} for row in rows],
        "present": sorted(found),
        "likely_holders": apps,
    }


def render(payload: dict) -> str:
    lines = ["串口体检", ""]
    for row in payload.get("ports", []):
        serial = row.get("serial") or "—"
        expected = row.get("expected_serial") or ""
        match = ""
        if expected:
            if row.get("serial_matches") is True:
                match = "（与配置一致）"
            elif row.get("serial_matches") is False:
                match = f"（配置为 {expected}，不一致）"
        lines.append(f"- {row['port']}: {row['verdict']}{match}")
        lines.append(f"    设备 {row.get('device') or '—'} · S/N {serial}"
                     f" · VID:PID {row.get('vid_pid') or '—'}")
        if row.get("error"):
            lines.append(f"    错误 {row['error']}")
    holders = payload.get("likely_holders") or []
    lines.append("")
    lines.append("可能占用串口的程序：" + ("、".join(holders) if holders else "未发现"))
    return "\n".join(lines)
