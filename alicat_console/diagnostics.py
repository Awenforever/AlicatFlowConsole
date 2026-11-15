"""Pure diagnostics: turn config + live snapshots into findings and fixes.

No Qt here on purpose — the rules must be testable without a display, and the
dialog should only have to render what this module decides.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .models import AppConfig, PortConfig
from .protocol import gas_matches


SEVERITY_ERROR = "error"
SEVERITY_WARN = "warn"
SEVERITY_INFO = "info"


@dataclass
class Finding:
    """One thing worth telling the operator, and what can be done about it."""

    severity: str
    title: str
    detail: str = ""
    fix: str | None = None
    fix_hint: str = ""
    data: dict = field(default_factory=dict)


@dataclass
class PortFix:
    """A stale COM number and the port that should replace it."""

    port_id: str
    old_port: str
    new_port: str = ""
    candidates: list[str] = field(default_factory=list)
    reason: str = ""

    @property
    def actionable(self) -> bool:
        return bool(self.new_port)


def _port_label(info: dict) -> str:
    device = str(info.get("device", "")).strip()
    description = str(info.get("description", "")).strip()
    return f"{device} · {description}" if description else device


def _same_hex(left, right) -> bool:
    """Compare a configured "0403" with the 0x403 an enumerate call returns."""
    def norm(value) -> str:
        if value is None or value == "":
            return ""
        if isinstance(value, int):
            return f"{value:04X}"
        text = str(value).strip().upper()
        if text.startswith("0X"):
            text = text[2:]
        return text[-4:].rjust(4, "0") if text.isdigit() or text.isalpha() else ""
    return bool(norm(left)) and norm(left) == norm(right)


def match_candidates(port: PortConfig, system_ports: list[dict],
                     used: set[str]) -> list[dict]:
    """System ports that could be the device this port config describes."""
    matches: list[dict] = []
    for info in system_ports:
        name = str(info.get("device", "")).strip().upper()
        if name in used:
            continue
        if port.vid and not _same_hex(port.vid, info.get("vid")):
            continue
        if port.pid and not _same_hex(port.pid, info.get("pid")):
            continue
        serial = str(port.serial_number or "").strip()
        if serial and serial != str(info.get("serial_number", "")).strip():
            continue
        matches.append(info)
    if port.vid or port.pid or port.serial_number:
        return matches
    # Nothing to match on: only a single unused candidate is safe to adopt.
    if len(matches) == 1:
        return matches
    return matches if len(matches) == 1 else []


def propose_port_fix(port: PortConfig, system_ports: list[dict],
                     used: set[str]) -> PortFix | None:
    """Return a fix when the configured COM is not present on this machine."""
    configured = (port.port or "").strip().upper()
    if not configured:
        return None
    names = {str(i.get("device", "")).strip().upper() for i in system_ports}
    if configured in names:
        return None
    free = {n for n in names} - used
    candidates = match_candidates(port, system_ports, used - {configured})
    fix = PortFix(port_id=port.id, old_port=configured,
                  reason=f"配置的 {configured} 在这台电脑上找不到")
    identifies = bool(port.vid or port.pid or port.serial_number)
    if len(candidates) == 1:
        fix.new_port = str(candidates[0]["device"])
    elif candidates:
        fix.candidates = [str(c.get("device")) for c in candidates]
    elif identifies:
        # The device this port describes is either unplugged or already used by
        # another port group.  Offering an unrelated free port would be a guess.
        fix.reason += "；按 VID/PID/序列号匹配到的端口已被其它串口组占用"
    else:
        fix.candidates = sorted(free)
    return fix


def _device_label(device) -> str:
    return device.label or device.id


def analyze(cfg: AppConfig, snapshots: list,
            system_ports: list[dict] | None = None,
            connected: bool = False,
            read_only: bool = False) -> list[Finding]:
    """Everything worth reporting, most severe first.

    ``system_ports=None`` means the machine could not be enumerated at all, so
    the port checks are skipped instead of calling every configured port
    missing.
    """
    findings: list[Finding] = []
    ports_known = system_ports is not None
    system_ports = [] if system_ports is None else system_ports
    devices = {d.id: d for d in cfg.devices if d.enabled}
    snaps = {s.device_id: s for s in snapshots}

    # ---- connections ------------------------------------------------
    used_ports = {d.port_id for d in devices.values()}
    for port_id in sorted(used_ports):
        port = next((p for p in cfg.ports if p.id == port_id), None)
        if port is None:
            findings.append(Finding(
                SEVERITY_ERROR,
                f"设备引用了不存在的串口组 {port_id}",
                "在全局设置的串口页补上这个串口组，或把设备改到已有串口组。",
                fix="open_settings", fix_hint="打开全局设置",
            ))
            continue
        if ports_known:
            # COM names already claimed by the other port groups must not be
            # proposed again: the operator configured them on purpose.
            claimed = {p.port.strip().upper() for p in cfg.ports
                       if p.port.strip() and p.id != port_id}
            fix = propose_port_fix(port, system_ports, claimed)
            if fix is not None:
                detail = fix.reason
                if fix.new_port:
                    detail += f"；系统里只有 {fix.new_port} 看起来是它"
                elif fix.candidates:
                    detail += "；可用端口：" + "、".join(fix.candidates)
                if fix.actionable:
                    fix_id, hint = "port", f"改用 {fix.new_port}"
                elif fix.candidates:
                    fix_id, hint = "port_options", "选择端口"
                else:
                    fix_id, hint = "open_settings", "打开全局设置"
                findings.append(Finding(
                    SEVERITY_ERROR,
                    f"串口组 {port_id} 的端口不存在",
                    detail,
                    fix=fix_id,
                    fix_hint=hint,
                    data={"port_fix": fix},
                ))

    if not connected:
        findings.append(Finding(
            SEVERITY_WARN, "尚未连接设备",
            "还没有连接设备。接好线后点「重新连接」。",
            fix="restart", fix_hint="重新连接",
        ))
    elif snapshots and all(not s.online for s in snapshots):
        findings.append(Finding(
            SEVERITY_ERROR, "所有设备都离线",
            "所有设备都没有响应。请确认端口和 Unit ID 是否正确。",
            fix="reconnect", fix_hint="重试连接",
        ))

    for snap in snapshots:
        device = devices.get(snap.device_id)
        name = _device_label(device) if device else snap.device_id
        if not snap.online:
            findings.append(Finding(
                SEVERITY_ERROR, f"{name} 离线",
                "这台设备没有响应。检查线缆和端口后点「重试连接」。",
                fix="reconnect", fix_hint="重试连接",
                data={"device_id": snap.device_id},
            ))
            continue
        if device and snap.gas and device.gas and not gas_matches(
                device.gas, snap.gas):
            findings.append(Finding(
                SEVERITY_ERROR, f"{name} 气体不一致",
                f"配置写的是 {device.gas}，仪表回读的是 {snap.gas}。",
                fix="open_device", fix_hint="打开设备设置",
                data={"device_id": snap.device_id},
            ))
        if snap.critical_status:
            findings.append(Finding(
                SEVERITY_ERROR, f"{name} 报告故障状态",
                "、".join(snap.critical_status),
                fix="open_device", fix_hint="打开设备设置",
                data={"device_id": snap.device_id},
            ))
        if snap.error:
            findings.append(Finding(
                SEVERITY_WARN, f"{name} 有错误信息", str(snap.error),
                fix="reconnect", fix_hint="重试连接",
                data={"device_id": snap.device_id},
            ))
        if snap.retry_count:
            findings.append(Finding(
                SEVERITY_WARN, f"{name} 正在重试",
                f"已重试 {snap.retry_count} 次，可能是线缆或端口被占用。",
                fix="reconnect", fix_hint="重试连接",
                data={"device_id": snap.device_id},
            ))
        if snap.latency_ms is not None and snap.latency_ms > 500:
            findings.append(Finding(
                SEVERITY_WARN, f"{name} 轮询延迟偏高",
                f"最近一次往返 {snap.latency_ms:.0f} ms，可以换 USB 口或降低通信负载。",
            ))

    # ---- configuration ----------------------------------------------
    seen_units: dict[tuple[str, str], list[str]] = {}
    for device in devices.values():
        seen_units.setdefault((device.port_id, device.unit_id), []).append(
            _device_label(device))
        if device.full_scale <= 0:
            findings.append(Finding(
                SEVERITY_ERROR, f"{_device_label(device)} 没有满量程",
                "满量程是百分比和安全上限的依据，请先在设备设置里填写。",
                fix="open_device", fix_hint="打开设备设置",
                data={"device_id": device.id},
            ))
    for (port_id, unit_id), labels in sorted(seen_units.items()):
        if len(labels) > 1:
            findings.append(Finding(
                SEVERITY_ERROR, f"Unit {unit_id} 在串口组 {port_id} 上重复",
                "同一个 Unit ID 只能对应一台仪表：" + "、".join(labels),
                fix="open_settings", fix_hint="打开全局设置",
            ))

    mapped = {m.device_id for m in cfg.excel.mappings if m.enabled and m.column}
    unbound = [_device_label(d) for d in devices.values() if d.id not in mapped]
    if unbound:
        findings.append(Finding(
            SEVERITY_WARN, f"{len(unbound)} 台设备没有选择来源列",
            "、".join(unbound) + " 还没有选择来源列，应用时会跳过它们。",
            fix="open_settings", fix_hint="打开全局设置",
        ))

    if not (cfg.excel.path or "").strip():
        findings.append(Finding(
            SEVERITY_INFO, "还没有加载 Excel 工况表",
            "没有工况表时只能手动设定单台设备。",
            fix="open_settings", fix_hint="打开全局设置",
        ))

    if read_only:
        findings.append(Finding(
            SEVERITY_INFO, "当前是只读模式",
            "只读模式下不会向仪表下发任何设定值。",
        ))

    order = {SEVERITY_ERROR: 0, SEVERITY_WARN: 1, SEVERITY_INFO: 2}
    findings.sort(key=lambda f: order.get(f.severity, 3))
    return findings
