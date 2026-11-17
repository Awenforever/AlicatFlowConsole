
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "discovery.py"
text = p.read_text(encoding="utf-8")

old = """    for port_index, info in enumerate(infos, start=1):
        if stopped():
            result.issues.append("扫描已取消。")
            break
        port = str(info.get("device", ""))
        if port.strip().upper() in skipped:
            continue"""
new = """    for port_index, info in enumerate(infos, start=1):
        if stopped():
            result.issues.append("扫描已取消。")
            break
        port = str(info.get("device", ""))
        if port.strip().upper() in skipped:
            continue
        # Alicat interfaces can be set to 9600/19200/38400.  Scanning only at
        # the factory default missed every unit whose baud had been changed.
        bauds = _candidate_bauds(cfg, port)"""
assert old in text, "loop anchor"
text = text.replace(old, new, 1)

old2 = """        port_cfg = PortConfig(
            id=f"scan_{port_index}", port=port, baud=19200,
            timeout_ms=120, retries=0,
        )
        transport = SerialTransport(port_cfg, read_only=True)
        opened = False
        try:
            transport.open()
            opened = True
        except Exception as exc:
            result.issues.append(f"{port}: {exc}")
            continue"""
new2 = """        transport = None
        opened = False
        baud_errors: list[str] = []
        for baud in bauds:
            port_cfg = PortConfig(
                id=f"scan_{port_index}", port=port, baud=baud,
                timeout_ms=120, retries=0,
            )
            candidate = SerialTransport(port_cfg, read_only=True)
            try:
                candidate.open()
            except Exception as exc:
                baud_errors.append(f"{baud} bps: {exc}")
                continue
            transport = candidate
            opened = True
            if progress and len(bauds) > 1:
                progress(f"{port}: 以 {baud} bps 探测…")
            break
        if transport is None:
            result.issues.append(f"{port}: " + "；".join(baud_errors))
            continue"""
assert old2 in text, "open anchor"
text = text.replace(old2, new2, 1)

# after a successful scan of a port, remember nothing extra; but stop probing
# other bauds and report the working one
old3 = """                if progress:
                    progress(f"{port}: 发现 Unit {letter} · {frame.gas}")"""
new3 = """                if progress:
                    progress(
                        f"{port} @ {transport.baud}: 发现 Unit {letter} · {frame.gas}")"""
assert old3 in text, "progress anchor"
text = text.replace(old3, new3, 1)

# helper
old4 = """def scan_ports(cfg: AppConfig, demo: bool = False,"""
new4 = '''def _candidate_bauds(cfg: AppConfig, port: str) -> list[int]:
    """Baud rates to try for one port, most likely first.

    A port already configured in the profile leads with its own baud; the
    rest of the Alicat-supported set follows so a device whose interface was
    reprogrammed still turns up in the scan.
    """
    standard = [19200, 9600, 38400, 57600, 115200]
    chosen: list[int] = []
    for port_cfg in getattr(cfg, "ports", []) or []:
        same_port = (port_cfg.port or "").strip().upper() == port.strip().upper()
        if same_port and port_cfg.baud:
            chosen.append(int(port_cfg.baud))
    for baud in standard:
        if baud not in chosen:
            chosen.append(baud)
    return chosen


def scan_ports(cfg: AppConfig, demo: bool = False,'''
assert old4 in text, "helper anchor"
text = text.replace(old4, new4, 1)
p.write_text(text, encoding="utf-8")
print("scan baud candidates added")
